#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"
# shellcheck disable=SC1091
source "$PROJECT_ROOT/versions.env"

VARIANT=cpu
case "${1:-}" in
    "") ;;
    --rocm) VARIANT=rocm ;;
    *) printf 'Usage: install-ollama.sh [--rocm]\n' >&2; exit 2 ;;
esac

[[ "$(uname -s)" == Linux && "$(id -u)" -eq 0 ]] || {
    printf 'Ollama native installation requires root on Linux.\n' >&2
    exit 2
}

ARCH="$(uname -m)"
case "$ARCH:$VARIANT" in
    x86_64:cpu) ASSET=ollama-linux-amd64.tar.zst; EXPECTED="$OLLAMA_AMD64_SHA256" ;;
    aarch64:cpu) ASSET=ollama-linux-arm64.tar.zst; EXPECTED="$OLLAMA_ARM64_SHA256" ;;
    x86_64:rocm) ASSET=ollama-linux-amd64-rocm.tar.zst; EXPECTED="$OLLAMA_AMD64_ROCM_SHA256" ;;
    *) printf 'Unsupported Ollama build: %s/%s\n' "$ARCH" "$VARIANT" >&2; exit 3 ;;
esac

installed_version=""
if command -v ollama >/dev/null 2>&1; then
    installed_version="$(ollama --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | tail -n1 || true)"
    if [[ "$installed_version" != "${OLLAMA_VERSION#v}" ]]; then
        printf 'Found Ollama %s, but ZAUR pins %s. Refusing to replace or use the existing installation.\n' \
            "${installed_version:-unknown}" "$OLLAMA_VERSION" >&2
        exit 5
    fi
else
    temporary="$(mktemp -d)"
    trap 'rm -rf -- "$temporary"' EXIT
    asset_path="$temporary/$ASSET"
    url="https://github.com/ollama/ollama/releases/download/$OLLAMA_VERSION/$ASSET"
    curl --fail --location --retry 3 --output "$asset_path" "$url"
    printf '%s  %s\n' "$EXPECTED" "$asset_path" | sha256sum --check --status || {
        printf 'Ollama release checksum mismatch; refusing to install.\n' >&2
        exit 4
    }
    tar --zstd -xf "$asset_path" -C /usr
fi

OLLAMA_BIN="$(command -v ollama)"
if [[ "$OLLAMA_BIN" != /usr/bin/ollama ]]; then
    printf 'Ollama is installed at %s; expected /usr/bin/ollama. Leaving its service untouched.\n' \
        "$OLLAMA_BIN" >&2
    exit 5
fi

if ! id -u ollama >/dev/null 2>&1; then
    useradd --system --home-dir /var/lib/ollama --create-home \
        --shell /usr/sbin/nologin ollama
fi
install -d -o ollama -g ollama -m 0750 /var/lib/ollama/models

unit=/etc/systemd/system/ollama.service
template="$PROJECT_ROOT/packaging/systemd/ollama.service"
command -v systemctl >/dev/null || { printf 'systemd is required for native Ollama.\n' >&2; exit 6; }
load_state="$(systemctl show ollama.service -p LoadState --value 2>/dev/null || true)"
if [[ "$load_state" == loaded ]]; then
    environment_files="$(systemctl show ollama.service -p EnvironmentFiles --value 2>/dev/null || true)"
    if [[ -n "$environment_files" ]]; then
        printf 'Existing Ollama service uses EnvironmentFile; refusing to trust an unparsed bind setting (%s).\n' \
            "$environment_files" >&2
        exit 6
    fi
    environment="$(systemctl show ollama.service -p Environment --value 2>/dev/null || true)"
    cloud_disabled=false
    while IFS= read -r assignment; do
        if [[ "$assignment" == OLLAMA_NO_CLOUD=1 ]]; then
            cloud_disabled=true
        elif [[ "$assignment" == OLLAMA_HOST=* ]]; then
            configured_host="${assignment#OLLAMA_HOST=}"
            case "$configured_host" in
                127.0.0.1|127.0.0.1:*|localhost|localhost:*|::1|::1:*|\[::1\]|\[::1\]:*) ;;
                *)
                    printf 'Existing Ollama service binds beyond loopback (%s); refusing to continue.\n' \
                        "$configured_host" >&2
                    exit 6
                    ;;
            esac
        fi
    done < <(printf '%s\n' "$environment" | tr ' ' '\n')
    if [[ "$cloud_disabled" != true ]]; then
        printf 'Existing Ollama service does not explicitly disable cloud features; refusing to continue.\n' >&2
        exit 6
    fi
elif [[ -e "$unit" ]]; then
    printf 'An Ollama unit exists but systemd does not report it loaded; refusing to replace it.\n' >&2
    exit 6
else
    install -o root -g root -m 0644 "$template" "$unit"
    systemctl daemon-reload
fi
systemctl enable --now ollama.service

printf 'Ollama %s is configured for loopback only.\n' "$OLLAMA_VERSION"
printf 'No Ollama models were downloaded.\n'
