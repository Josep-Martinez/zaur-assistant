#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
# versions.env is a checked-in, non-secret lock file.
# shellcheck disable=SC1091
source "$PROJECT_ROOT/versions.env"

INSTALL_DIR=""
HERMES_HOME="${HERMES_HOME:-}"

usage() {
    cat <<'EOF'
Usage: install-hermes.sh --install-dir DIR --hermes-home DIR
Installs the exact Hermes source pin in versions.env using its upstream installer.
EOF
}

while (($#)); do
    case "$1" in
        --install-dir)
            [[ $# -ge 2 ]] || { usage >&2; exit 2; }
            INSTALL_DIR="$2"
            shift 2
            ;;
        --hermes-home)
            [[ $# -ge 2 ]] || { usage >&2; exit 2; }
            HERMES_HOME="$2"
            shift 2
            ;;
        --help|-h)
            usage
            exit 0
            ;;
        *)
            printf 'Unknown option: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

[[ -n "$INSTALL_DIR" && -n "$HERMES_HOME" ]] || { usage >&2; exit 2; }
[[ "$HERMES_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
    printf 'Hermes commit must be a full 40-character SHA.\n' >&2
    exit 3
}

mkdir -p "$HOME/.cache/zaur" "$HOME/.local/bin" "$HERMES_HOME"
SOURCE_DIR="$HOME/.cache/zaur/hermes-source-$HERMES_COMMIT"
HERMES_COMMAND="$HOME/.local/bin/hermes"
export HERMES_HOME

if [[ -d "$SOURCE_DIR/.git" ]]; then
    actual="$(git -C "$SOURCE_DIR" rev-parse HEAD)"
    [[ "$actual" == "$HERMES_COMMIT" ]] || {
        printf 'Cached Hermes source has unexpected revision %s.\n' "$actual" >&2
        exit 4
    }
else
    [[ ! -e "$SOURCE_DIR" ]] || {
        printf 'Refusing to overwrite non-Git Hermes source path: %s\n' "$SOURCE_DIR" >&2
        exit 4
    }
    git clone --quiet --depth 1 --branch "$HERMES_VERSION" \
        "$HERMES_REPOSITORY" "$SOURCE_DIR"
    actual="$(git -C "$SOURCE_DIR" rev-parse HEAD)"
    [[ "$actual" == "$HERMES_COMMIT" ]] || {
        printf 'Hermes tag %s resolved to %s, expected %s.\n' \
            "$HERMES_VERSION" "$actual" "$HERMES_COMMIT" >&2
        exit 5
    }
fi

if [[ -d "$INSTALL_DIR/.git" ]]; then
    actual="$(git -C "$INSTALL_DIR" rev-parse HEAD)"
    [[ "$actual" == "$HERMES_COMMIT" ]] || {
        printf 'Existing Hermes installation at %s does not match the exact pin.\n' \
            "$INSTALL_DIR" >&2
        exit 6
    }
elif [[ -d "$INSTALL_DIR" ]]; then
    if [[ -z "$(find "$INSTALL_DIR" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
        rmdir "$INSTALL_DIR"
    else
        printf 'Refusing to overwrite existing Hermes directory: %s\n' "$INSTALL_DIR" >&2
        exit 6
    fi
fi

if [[ -e "$HERMES_COMMAND" && ! -x "$HERMES_COMMAND" ]]; then
    printf 'Hermes launcher path exists but is not executable: %s\n' "$HERMES_COMMAND" >&2
    exit 8
fi

if [[ ! -x "$HERMES_COMMAND" ]] || [[ ! -d "$INSTALL_DIR/.git" ]]; then
    bash "$SOURCE_DIR/scripts/install.sh" \
        --commit "$HERMES_COMMIT" \
        --dir "$INSTALL_DIR" \
        --hermes-home "$HERMES_HOME" \
        --non-interactive \
        --skip-browser \
        --skip-computer-use
fi

if [[ ! -x "$HERMES_COMMAND" ]]; then
    printf 'Hermes upstream launcher was not created: %s\n' "$HERMES_COMMAND" >&2
    exit 7
fi

actual="$(git -C "$INSTALL_DIR" rev-parse HEAD)"
[[ "$actual" == "$HERMES_COMMIT" ]] || {
    printf 'Installed Hermes source is %s, expected %s.\n' \
        "$actual" "$HERMES_COMMIT" >&2
    exit 8
}

version_output="$("$HERMES_COMMAND" --version 2>&1 || true)"
[[ "$version_output" == *"${HERMES_VERSION#v}"* ]] || {
    printf 'Pinned Hermes launcher did not report version %s.\n' "$HERMES_VERSION" >&2
    exit 9
}

printf 'Installed Hermes %s at commit %s.\n' "$HERMES_VERSION" "$HERMES_COMMIT"
