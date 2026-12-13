ARG UBUNTU_IMAGE=ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

# Keep only the libraries required to run the service in the shared base. The
# builder adds tools needed to stage and install Hermes; the final target does
# not inherit those packages or the vendored source tree.
FROM ${UBUNTU_IMAGE} AS runtime-base

ARG DEBIAN_FRONTEND=noninteractive

COPY scripts/apt-get-update-retry.sh /usr/local/bin/zaur-apt-get-update-retry
RUN chmod 0755 /usr/local/bin/zaur-apt-get-update-retry \
    && /usr/local/bin/zaur-apt-get-update-retry \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libc6=2.39-0ubuntu8.13 \
        libc-bin=2.39-0ubuntu8.13 \
        libatomic1 \
        python3 \
        python3-venv \
    && rm -f /usr/local/bin/zaur-apt-get-update-retry \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 zaur \
    && useradd --uid 10001 --gid 10001 --create-home --home-dir /home/zaur \
        --shell /bin/bash --no-log-init zaur \
    && install -d -o 10001 -g 10001 \
        /home/zaur/.local/bin \
        /opt/zaur/config \
        /opt/zaur/hermes-runtime \
        /opt/zaur/scripts \
        /opt/zaur/scripts/macos \
        /opt/hermes-agent \
        /var/lib/zaur/hermes \
        /var/lib/zaur/config \
        /var/lib/zaur/credentials \
        /var/lib/zaur/cache

ENV HOME=/home/zaur \
    HERMES_HOME=/var/lib/zaur/hermes \
    PATH=/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

FROM runtime-base AS hermes-builder

ARG DEBIAN_FRONTEND=noninteractive

# The upstream installer uses uv only to bootstrap PM. Keep its interpreter
# under HERMES_HOME so PM's selected runtime symlink remains valid after the
# builder stage is discarded and a new named volume is seeded.
ENV UV_PYTHON_INSTALL_DIR=/var/lib/zaur/hermes/tools/uv-bootstrap-python \
    UV_CACHE_DIR=/var/lib/zaur/cache/uv

COPY scripts/apt-get-update-retry.sh /usr/local/bin/zaur-apt-get-update-retry
RUN chmod 0755 /usr/local/bin/zaur-apt-get-update-retry \
    && /usr/local/bin/zaur-apt-get-update-retry \
    && apt-get install -y --no-install-recommends \
        curl \
        git \
        python3-pip \
    && rm -f /usr/local/bin/zaur-apt-get-update-retry \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=10001:10001 config/hermes.yaml /opt/zaur/config/hermes.yaml
COPY --chown=10001:10001 engine/ /opt/zaur/engine/
COPY --chown=10001:10001 scripts/container-entrypoint.sh /opt/zaur/scripts/container-entrypoint.sh
COPY --chown=10001:10001 scripts/container-health.py /opt/zaur/scripts/container-health.py
COPY --chown=10001:10001 scripts/config_audit.py /opt/zaur/scripts/config_audit.py
COPY --chown=10001:10001 scripts/check_hermes_runtime_artifacts.py /opt/zaur/scripts/check_hermes_runtime_artifacts.py
COPY --chown=10001:10001 scripts/prune_hermes_runtime.py /opt/zaur/scripts/prune_hermes_runtime.py
COPY --chown=10001:10001 scripts/stage_hermes_payload.py /opt/zaur/scripts/stage_hermes_payload.py
COPY --chown=10001:10001 scripts/install-hermes.sh /opt/zaur/scripts/install-hermes.sh
COPY --chown=10001:10001 versions.env /opt/zaur/versions.env

USER 10001:10001
WORKDIR /opt/zaur

RUN ./scripts/install-hermes.sh \
        --install-dir /opt/hermes-agent \
        --hermes-home /var/lib/zaur/hermes \
    && python3 ./scripts/prune_hermes_runtime.py --profile zaur-locked \
    && python3 ./scripts/check_hermes_runtime_artifacts.py --runtime-profile zaur-locked

# Final image: copy only the filtered install and its launcher. The upstream
# source stays in the builder stage and remains intact in the repository.
FROM runtime-base AS runtime

COPY --from=hermes-builder --chown=10001:10001 /opt/hermes-agent/ /opt/hermes-agent/
COPY --from=hermes-builder --chown=10001:10001 /home/zaur/.local/bin/hermes /home/zaur/.local/bin/hermes
# Runtime executables and dependency environments live in the immutable image
# tree. The entrypoint links HERMES_HOME/tools and installs to these directories
# on a new data volume, and refuses automatic migration of populated legacy trees.
COPY --from=hermes-builder --chown=10001:10001 /var/lib/zaur/hermes/tools/ /opt/zaur/hermes-runtime/tools/
COPY --from=hermes-builder --chown=10001:10001 /var/lib/zaur/hermes/installs/ /opt/zaur/hermes-runtime/installs/
COPY --chown=10001:10001 config/hermes.yaml /opt/zaur/config/hermes.yaml
COPY --chown=10001:10001 scripts/container-entrypoint.sh /opt/zaur/scripts/container-entrypoint.sh
COPY --chown=10001:10001 scripts/container-health.py /opt/zaur/scripts/container-health.py
COPY --chown=10001:10001 scripts/config_audit.py /opt/zaur/scripts/config_audit.py
COPY --chown=10001:10001 scripts/check_hermes_runtime_artifacts.py /opt/zaur/scripts/check_hermes_runtime_artifacts.py
COPY --chown=10001:10001 scripts/macos/stdio_ollama_bridge.py /opt/zaur/scripts/macos/stdio_ollama_bridge.py
COPY --chown=10001:10001 scripts/macos/isolated_gateway_supervisor.py /opt/zaur/scripts/macos/isolated_gateway_supervisor.py
COPY --chown=10001:10001 scripts/zaur_live_chat.py /opt/zaur/scripts/zaur_live_chat.py
COPY --chown=10001:10001 scripts/macos/zaur_memory_admin.py /opt/zaur/scripts/zaur_memory_admin.py
COPY --chown=10001:10001 versions.env /opt/zaur/versions.env

USER 10001:10001
WORKDIR /opt/zaur

ENTRYPOINT ["/opt/zaur/scripts/container-entrypoint.sh"]
CMD ["hermes", "gateway", "run"]
