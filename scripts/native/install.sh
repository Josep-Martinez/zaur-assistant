#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"
# shellcheck disable=SC1091
source "$PROJECT_ROOT/versions.env"

DRY_RUN=false
SKIP_OLLAMA=false
UPDATE=false
CLI_ARGS=("$@")

usage() {
    cat <<'EOF'
Usage: ./install.sh [--dry-run] [--skip-ollama] [--update]

Installs ZAUR natively on Ubuntu 24.04 or Linux Mint 22.3 (Noble),
AMD64 or ARM64. It does not install models or enable any messaging channel.
EOF
}

while (($#)); do
    case "$1" in
        --dry-run) DRY_RUN=true; shift ;;
        --skip-ollama) SKIP_OLLAMA=true; shift ;;
        --update) UPDATE=true; shift ;;
        --help|-h) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done

if [[ "$(uname -s)" != Linux ]]; then
    printf 'Native installation requires Linux; this command made no changes.\n' >&2
    exit 10
fi

# shellcheck disable=SC1091
source /etc/os-release
case "$ID:$VERSION_ID:${UBUNTU_CODENAME:-}" in
    ubuntu:24.04:*|ubuntu:24.04.*:*) ;;
    linuxmint:22.3:noble) ;;
    *) printf 'Unsupported OS: %s %s (Ubuntu codename %s).\n' \
        "$ID" "$VERSION_ID" "${UBUNTU_CODENAME:-unknown}" >&2; exit 11 ;;
esac

ARCH="$(uname -m)"
case "$ARCH" in
    x86_64|aarch64) ;;
    *) printf 'Unsupported architecture: %s\n' "$ARCH" >&2; exit 12 ;;
esac

if [[ "$DRY_RUN" == true ]]; then
    printf 'Validated %s %s on %s. Planned native install; no changes made.\n' \
        "$ID" "$VERSION_ID" "$ARCH"
    printf 'Hermes %s (%s); Ollama %s; model downloads disabled.\n' \
        "$HERMES_VERSION" "$HERMES_COMMIT" "$OLLAMA_VERSION"
    exit 0
fi

if [[ -f "$PROJECT_ROOT/.gitmodules" ]]; then
    git -C "$PROJECT_ROOT" submodule update --init --recursive
fi

if [[ "$(id -u)" -ne 0 ]]; then
    command -v sudo >/dev/null || {
        printf 'sudo is required to install system packages and services.\n' >&2
        exit 13
    }
    exec sudo -- /bin/bash "$SCRIPT_DIR/install.sh" "${CLI_ARGS[@]}"
fi

command -v systemctl >/dev/null || {
    printf 'systemd is required for the native service.\n' >&2
    exit 14
}

apt-get update
apt-get install -y --no-install-recommends \
    ca-certificates curl git python3 python3-venv zstd \
    "age=$AGE_APT_VERSION"

if [[ "$UPDATE" == true && -L /opt/zaur/current ]]; then
    install -d -o root -g root -m 0700 /var/lib/zaur/backups
    python3 /opt/zaur/current/scripts/backup_tool.py create \
        --data-dir /var/lib/zaur/hermes \
        --config-dir /var/lib/zaur/config \
        --credentials-dir /var/lib/zaur/credentials \
        --backup-dir /var/lib/zaur/backups
fi

if [[ "$SKIP_OLLAMA" != true ]]; then
    /bin/bash "$SCRIPT_DIR/install-ollama.sh"
fi

if getent passwd zaur >/dev/null; then
    current_home="$(getent passwd zaur | cut -d: -f6)"
    current_shell="$(getent passwd zaur | cut -d: -f7)"
    if [[ "$current_home" != /var/lib/zaur || "$current_shell" != /usr/sbin/nologin ]]; then
        printf 'The existing zaur account is not the expected system account; refusing to alter it.\n' >&2
        exit 15
    fi
else
    getent group zaur >/dev/null || groupadd --system zaur
    useradd --system --gid zaur --home-dir /var/lib/zaur \
        --no-create-home --shell /usr/sbin/nologin zaur
fi

install -d -o root -g root -m 0755 /opt/zaur /opt/zaur/releases
install -d -o root -g root -m 0755 /var/lib/zaur
install -d -o zaur -g zaur -m 0700 \
    /var/lib/zaur/hermes /var/lib/zaur/cache
install -d -o root -g zaur -m 0750 /var/lib/zaur/config
install -d -o root -g root -m 0700 /var/lib/zaur/credentials
install -d -o zaur -g zaur -m 0700 /var/lib/zaur/.cache /var/lib/zaur/.cache/zaur
install -d -o zaur -g zaur -m 0750 /var/lib/zaur/.local /var/lib/zaur/.local/bin

if [[ ! -e /var/lib/zaur/config/config.yaml ]]; then
    install -o root -g zaur -m 0640 "$PROJECT_ROOT/config/hermes.yaml" \
        /var/lib/zaur/config/config.yaml
fi
if [[ ! -e /var/lib/zaur/credentials/.env ]]; then
    install -o root -g root -m 0600 /dev/null /var/lib/zaur/credentials/.env
fi
if [[ ! -e /etc/zaur/runtime.env ]]; then
    install -d -o root -g root -m 0755 /etc/zaur
    cat > /etc/zaur/runtime.env <<'EOF'
HERMES_HOME=/var/lib/zaur/hermes
HOME=/var/lib/zaur
XDG_CACHE_HOME=/var/lib/zaur/cache
ZAUR_CONFIG_FILE=/var/lib/zaur/config/config.yaml
ZAUR_CREDENTIALS_FILE=/var/lib/zaur/credentials/.env
ZAUR_DEFAULT_CONFIG_FILE=/opt/zaur/current/config/hermes.yaml
ZAUR_LLM_BASE_URL=http://127.0.0.1:11434/v1
ZAUR_MODEL_NAME=SET_LOCAL_MODEL_NAME
EOF
    chmod 0600 /etc/zaur/runtime.env
fi

BUILD_ID="$(
    cd "$PROJECT_ROOT"
    find . -type f \
        ! -path './.git/*' ! -path './.zaur/*' ! -path './backups/*' \
        ! -name '.env' ! -name '.env.*' ! -name '*.age' ! -path '*/__pycache__/*' \
        -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
)"
RELEASE_DIR="/opt/zaur/releases/$BUILD_ID"
if [[ ! -d "$RELEASE_DIR" ]]; then
    staging="$(mktemp -d /opt/zaur/releases/.staging.XXXXXX)"
    trap 'rm -rf -- "$staging"' EXIT
    tar -C "$PROJECT_ROOT" \
        --exclude=.git --exclude=.zaur --exclude=backups \
        --exclude=.env --exclude='.env.*' --exclude='*.age' \
        --exclude='__pycache__' -cf - . | tar -C "$staging" -xf -
    chown -R root:root "$staging"
    chmod -R go-w "$staging"
    mv "$staging" "$RELEASE_DIR"
    trap - EXIT
fi

if [[ -e /opt/zaur/current && ! -L /opt/zaur/current ]]; then
    printf '/opt/zaur/current exists and is not a symlink; refusing to replace it.\n' >&2
    exit 16
fi
ln -s "$RELEASE_DIR" "/opt/zaur/current.new.$$"
mv -f "/opt/zaur/current.new.$$" /opt/zaur/current

HERMES_INSTALL_DIR="/opt/zaur/hermes/$HERMES_COMMIT"
install -d -o root -g zaur -m 0770 /opt/zaur/hermes
install -d -o zaur -g zaur -m 0755 "$HERMES_INSTALL_DIR"
runuser -u zaur -- env \
    HOME=/var/lib/zaur \
    HERMES_HOME=/var/lib/zaur/hermes \
    PATH=/var/lib/zaur/.local/bin:/usr/local/bin:/usr/bin:/bin \
    /bin/bash "$RELEASE_DIR/scripts/install-hermes.sh" \
        --install-dir "$HERMES_INSTALL_DIR" \
        --hermes-home /var/lib/zaur/hermes
chown -R root:root "$HERMES_INSTALL_DIR"
chmod -R go-w "$HERMES_INSTALL_DIR"
chown -R root:zaur /var/lib/zaur/.local /var/lib/zaur/.cache/zaur
chmod 0750 /var/lib/zaur/.local /var/lib/zaur/.local/bin
chmod -R go-w /var/lib/zaur/.local /var/lib/zaur/.cache/zaur
chmod 0750 /opt/zaur/hermes
chown root:zaur /var/lib/zaur
chmod 0750 /var/lib/zaur

service_unit=/etc/systemd/system/zaur.service
if [[ -e "$service_unit" ]] && ! cmp -s "$RELEASE_DIR/packaging/systemd/zaur.service" "$service_unit"; then
    printf 'Existing zaur.service differs; preserve it and review before updating.\n' >&2
    exit 17
fi
install -o root -g root -m 0644 "$RELEASE_DIR/packaging/systemd/zaur.service" "$service_unit"
if [[ -e /usr/local/bin/zaur && ! -L /usr/local/bin/zaur ]]; then
    printf '/usr/local/bin/zaur exists and is not a symlink; refusing to replace it.\n' >&2
    exit 18
fi
ln -sfn /opt/zaur/current/scripts/zaur /usr/local/bin/zaur
systemctl daemon-reload
if [[ "$UPDATE" == true ]]; then
    systemctl restart zaur.service
else
    systemctl enable --now zaur.service
fi

printf 'ZAUR installed natively from %s.\n' "$RELEASE_DIR"
printf 'No model was downloaded. Set ZAUR_MODEL_NAME in /etc/zaur/runtime.env before using inference.\n'
