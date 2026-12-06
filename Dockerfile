ARG UBUNTU_IMAGE=ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM ${UBUNTU_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
ARG HERMES_VERSION=v0.23.6
ARG HERMES_COMMIT=a6d60eda2aa6d0bf59189a79647ca8e35600a141
ARG HERMES_REPOSITORY=https://github.com/NousResearch/hermes-agent.git

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        python3 \
        python3-pip \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 zaur \
    && useradd --uid 10001 --gid 10001 --create-home --home-dir /home/zaur \
        --shell /bin/bash --no-log-init zaur \
    && install -d -o 10001 -g 10001 \
        /opt/zaur/scripts \
        /opt/hermes-agent \
        /var/lib/zaur/hermes \
        /var/lib/zaur/config \
        /var/lib/zaur/credentials \
        /var/lib/zaur/cache

COPY --chown=10001:10001 config/hermes.yaml /opt/zaur/config/hermes.yaml
COPY --chown=10001:10001 scripts/container-entrypoint.sh /opt/zaur/scripts/container-entrypoint.sh
COPY --chown=10001:10001 scripts/container-health.py /opt/zaur/scripts/container-health.py
COPY --chown=10001:10001 scripts/llm_gateway.py /opt/zaur/scripts/llm_gateway.py
COPY --chown=10001:10001 scripts/config_audit.py /opt/zaur/scripts/config_audit.py
COPY --chown=10001:10001 scripts/install-hermes.sh /opt/zaur/scripts/install-hermes.sh
COPY --chown=10001:10001 versions.env /opt/zaur/versions.env

USER 10001:10001
WORKDIR /opt/zaur

ENV HOME=/home/zaur \
    HERMES_HOME=/var/lib/zaur/hermes \
    PATH=/home/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN HERMES_VERSION="${HERMES_VERSION}" \
    HERMES_COMMIT="${HERMES_COMMIT}" \
    HERMES_REPOSITORY="${HERMES_REPOSITORY}" \
    ./scripts/install-hermes.sh \
        --install-dir /opt/hermes-agent \
        --hermes-home /var/lib/zaur/hermes

ENTRYPOINT ["/opt/zaur/scripts/container-entrypoint.sh"]
CMD ["hermes", "gateway", "run"]
