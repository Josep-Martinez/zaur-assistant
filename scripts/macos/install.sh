#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd -P)"
# shellcheck disable=SC1091
source "$PROJECT_ROOT/versions.env"

DRY_RUN=false
ENABLE_LAUNCHD=false
while (($#)); do
    case "$1" in
        --dry-run) DRY_RUN=true; shift ;;
        --enable-launchd) ENABLE_LAUNCHD=true; shift ;;
        --update) shift ;;
        --skip-ollama) shift ;;
        --help|-h)
            cat <<'HELP'
Usage: ./install.sh [--dry-run] [--enable-launchd] [--update]

Installs the pinned Hermes release into user-local paths on macOS.
No global packages, sudo, account connections, or model downloads.
Use --enable-launchd to register a per-user LaunchAgent.
HELP
            exit 0
            ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
    esac
done

[[ "$(uname -s)" == Darwin ]] || {
    printf 'macOS installation requires Darwin.\n' >&2
    exit 10
}
ARCH="$(uname -m)"
case "$ARCH" in arm64|x86_64) ;; *) printf 'Unsupported macOS architecture: %s\n' "$ARCH" >&2; exit 12 ;; esac
command -v git >/dev/null || { printf 'Git is required; install it separately.\n' >&2; exit 13; }
command -v python3 >/dev/null || { printf 'Python 3 is required for local configuration.\n' >&2; exit 13; }

BASE_DIR="${ZAUR_HOME:-$HOME/Library/Application Support/ZAUR}"
HERMES_HOME="$BASE_DIR/hermes"
RUNTIME_HOME="$BASE_DIR/runtime-home"
CONFIG_DIR="$BASE_DIR/config"
CREDENTIALS_DIR="$BASE_DIR/credentials"
CONFIG_FILE="$CONFIG_DIR/config.yaml"
INSTALL_DIR="$BASE_DIR/releases/hermes-$HERMES_COMMIT"

if [[ "$DRY_RUN" == true ]]; then
    printf 'Validated macOS %s on %s. Planned user-local Hermes %s at %s.\n' \
        "$(sw_vers -productVersion)" "$ARCH" "$HERMES_VERSION" "$INSTALL_DIR"
    printf 'No global packages, launchd job, model, or account will be created by the default install.\n'
    exit 0
fi

if [[ "$ENABLE_LAUNCHD" == true && -z "${ZAUR_MODEL_NAME:-}" ]]; then
    printf 'Set ZAUR_MODEL_NAME to a model already installed in Ollama before enabling LaunchAgent. No model will be downloaded.\n' >&2
    exit 14
fi

if [[ -f "$PROJECT_ROOT/.gitmodules" ]]; then
    git -C "$PROJECT_ROOT" submodule update --init --recursive
fi

install -d -m 0700 "$BASE_DIR" "$HERMES_HOME" "$RUNTIME_HOME" "$CONFIG_DIR" "$CREDENTIALS_DIR" \
    "$BASE_DIR/releases" "$BASE_DIR/logs"
if [[ ! -e "$CONFIG_FILE" ]]; then
    install -m 0600 "$PROJECT_ROOT/config/hermes.yaml" "$CONFIG_FILE"
fi
if [[ -e "$HERMES_HOME/config.yaml" || -L "$HERMES_HOME/config.yaml" ]]; then
    if [[ -L "$HERMES_HOME/config.yaml" ]]; then
        existing_target="$(readlink "$HERMES_HOME/config.yaml")"
        if [[ "$existing_target" != "$CONFIG_FILE" ]]; then
            printf 'Existing Hermes config link points elsewhere; refusing to replace it.\n' >&2
            exit 15
        fi
    elif cmp -s "$HERMES_HOME/config.yaml" "$CONFIG_FILE"; then
        if [[ -e "$HERMES_HOME/config.yaml.zaur-preserved" ]]; then
            printf 'A preserved config already exists; refusing to replace it.\n' >&2
            exit 16
        fi
        mv "$HERMES_HOME/config.yaml" "$HERMES_HOME/config.yaml.zaur-preserved"
        ln -s "$CONFIG_FILE" "$HERMES_HOME/config.yaml"
    else
        printf 'Existing Hermes config differs from ZAUR config; preserve it and resolve the conflict manually.\n' >&2
        exit 16
    fi
else
    ln -s "$CONFIG_FILE" "$HERMES_HOME/config.yaml"
fi
if [[ ! -e "$HERMES_HOME/.env" && ! -L "$HERMES_HOME/.env" ]]; then
    install -m 0600 /dev/null "$HERMES_HOME/.env"
fi
chmod 0700 "$BASE_DIR" "$HERMES_HOME" "$CONFIG_DIR" "$CREDENTIALS_DIR" "$BASE_DIR/logs"
chmod 0600 "$CONFIG_FILE" "$HERMES_HOME/.env"

HOME="$RUNTIME_HOME" HERMES_HOME="$HERMES_HOME" /bin/bash "$PROJECT_ROOT/scripts/install-hermes.sh" \
    --install-dir "$INSTALL_DIR" \
    --hermes-home "$HERMES_HOME"

if [[ "$ENABLE_LAUNCHD" == true ]]; then
    python3 "$PROJECT_ROOT/scripts/macos/write-launch-agent.py" \
        --hermes "$RUNTIME_HOME/.local/bin/hermes" \
        --home "$HERMES_HOME" \
        --runtime-home "$RUNTIME_HOME" \
        --model "$ZAUR_MODEL_NAME" \
        --base-dir "$BASE_DIR"
    launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.zaur.hermes.plist"
    launchctl kickstart -k "gui/$(id -u)/com.zaur.hermes"
fi

printf 'Hermes %s installed for the current macOS user.\n' "$HERMES_VERSION"
printf 'Hermes data: %s\n' "$HERMES_HOME"
printf 'Hermes and the local Webapp have not been started automatically.\n'
printf 'The upstream Webapp remains disabled because it exposes host commands and files.\n'
printf 'No Ollama model was downloaded and no account was connected.\n'
