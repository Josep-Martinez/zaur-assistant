#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
# versions.env is a checked-in, non-secret lock file.
# shellcheck disable=SC1091
source "$PROJECT_ROOT/versions.env"

SOURCE_DIR="$PROJECT_ROOT/engine"
PAYLOAD_SCRIPT="$PROJECT_ROOT/scripts/stage_hermes_payload.py"
INSTALL_DIR=""
HERMES_HOME="${HERMES_HOME:-}"
BUILD_IN_PROGRESS=false

usage() {
    cat <<'EOF'
Usage: install-hermes.sh --install-dir DIR --hermes-home DIR
Installs the vendored Hermes source in engine/ at the pin in versions.env.
Hermes source is never cloned or fetched from upstream by this script.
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
[[ "$INSTALL_DIR" == /* && "$HERMES_HOME" == /* ]] || {
    printf 'Install and data paths must be absolute.\n' >&2
    exit 3
}
[[ "$HERMES_VERSION" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    printf 'Hermes version in versions.env is not a stable vX.Y.Z pin.\n' >&2
    exit 3
}
[[ "$HERMES_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
    printf 'Hermes commit in versions.env must be a full 40-character SHA.\n' >&2
    exit 3
}
[[ -d "$SOURCE_DIR" && ! -L "$SOURCE_DIR" ]] || {
    printf 'Vendored Hermes source is missing or is a symlink: %s\n' "$SOURCE_DIR" >&2
    exit 4
}
[[ -f "$PAYLOAD_SCRIPT" && ! -L "$PAYLOAD_SCRIPT" ]] || {
    printf 'Hermes payload staging validator is missing or is a symlink: %s\n' "$PAYLOAD_SCRIPT" >&2
    exit 4
}
for required in LICENSE pyproject.toml uv.lock pm/lock.json scripts/install.sh \
    scripts/write_install_stamp.py hermes_cli/_launchers.py; do
    [[ -f "$SOURCE_DIR/$required" ]] || {
        printf 'Vendored Hermes source is incomplete; missing %s\n' "$SOURCE_DIR/$required" >&2
        exit 4
    }
done
if [[ -n "$(find "$SOURCE_DIR" \( -name .git -o -name .gitmodules \) -print -quit)" ]]; then
    printf 'Vendored Hermes must be plain source without nested Git metadata or submodules.\n' >&2
    exit 4
fi
SOURCE_SYMLINK="$(find "$SOURCE_DIR" -type l -print -quit)"
if [[ -n "$SOURCE_SYMLINK" ]]; then
    printf 'Vendored Hermes contains a symlink; review the source tree before installation: %s\n' "$SOURCE_SYMLINK" >&2
    exit 4
fi

export HERMES_HOME
HERMES_COMMAND="$HOME/.local/bin/hermes"
MARKER="$INSTALL_DIR/.zaur-vendor.json"

if [[ -L "$INSTALL_DIR" ]]; then
    printf 'Refusing a symlink as the Hermes install directory: %s\n' "$INSTALL_DIR" >&2
    exit 5
fi
if [[ -L "$MARKER" ]]; then
    printf 'Refusing a symlink as the Hermes source marker: %s\n' "$MARKER" >&2
    exit 5
fi
if [[ -e "$MARKER" && ! -f "$MARKER" ]]; then
    printf 'Hermes source marker is not a regular file: %s\n' "$MARKER" >&2
    exit 5
fi
if [[ -f "$MARKER" ]]; then
    python3 - "$MARKER" "$HERMES_VERSION" "$HERMES_COMMIT" <<'PY'
import json
import sys
from pathlib import Path

marker = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if marker.get("version") != sys.argv[2] or marker.get("commit") != sys.argv[3]:
    raise SystemExit("Existing Hermes installation has a different ZAUR source pin.")
PY
    python3 "$PAYLOAD_SCRIPT" verify \
        --source "$SOURCE_DIR" \
        --destination "$INSTALL_DIR" \
        --version "$HERMES_VERSION" \
        --commit "$HERMES_COMMIT"
    [[ -f "$INSTALL_DIR/install-stamp.json" && -x "$INSTALL_DIR/.hermes/bin/hermes" \
        && -x "$HERMES_COMMAND" ]] || {
        printf 'Existing Hermes install is incomplete; preserve it and repair it explicitly.\n' >&2
        exit 6
    }
    printf 'Hermes %s (%s) is already installed from the recorded local source.\n' \
        "$HERMES_VERSION" "$HERMES_COMMIT"
    exit 0
fi

if [[ -e "$INSTALL_DIR" && ! -d "$INSTALL_DIR" ]]; then
    printf 'Install path exists and is not a directory: %s\n' "$INSTALL_DIR" >&2
    exit 5
fi
if [[ -d "$INSTALL_DIR" && -n "$(find "$INSTALL_DIR" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
    printf 'Refusing to overwrite an existing unmarked Hermes directory: %s\n' "$INSTALL_DIR" >&2
    exit 5
fi

mkdir -p "$HOME/.local/bin" "$HERMES_HOME" "$INSTALL_DIR"
BUILD_IN_PROGRESS=true
cleanup_partial_source() {
    local status=$?
    if [[ "$status" -ne 0 && "$BUILD_IN_PROGRESS" == true ]]; then
        # The install directory can be owned by this user while its parent
        # (for example /opt in a non-root container build) is not writable.
        # Remove the partial contents and keep the empty directory so retries
        # remain admissible without requiring permission to unlink its parent.
        if ! find "$INSTALL_DIR" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +; then
            printf 'Could not clean the partial Hermes install contents: %s\n' "$INSTALL_DIR" >&2
        fi
    fi
    exit "$status"
}
trap cleanup_partial_source EXIT

PAYLOAD_MANIFEST_SHA256="$(python3 "$PAYLOAD_SCRIPT" create \
    --source "$SOURCE_DIR" \
    --destination "$INSTALL_DIR" \
    --version "$HERMES_VERSION" \
    --commit "$HERMES_COMMIT")"
[[ "$PAYLOAD_MANIFEST_SHA256" =~ ^[0-9a-f]{64}$ ]] || {
    printf 'Hermes payload staging returned an invalid manifest hash.\n' >&2
    exit 7
}

# Use the upstream dependency manager and pinned lockfiles, but invoke only its
# dependency stage. The upstream all-extra closure is intentionally retained
# until a smaller profile has import and runtime regression coverage.
/bin/bash "$INSTALL_DIR/scripts/install.sh" \
    --stage python-deps \
    --dir "$INSTALL_DIR" \
    --hermes-home "$HERMES_HOME" \
    --non-interactive \
    --skip-browser \
    --skip-computer-use

# Hermes' normal products stage also builds its TUI and legacy Dashboard. ZAUR
# uses neither here; publish only the supported CLI launchers through the
# upstream source-install launcher implementation.
python3 -I -B "$INSTALL_DIR/hermes_cli/_launchers.py" "$HOME/.local/bin"
python3 -I -B "$INSTALL_DIR/scripts/write_install_stamp.py" \
    --output "$INSTALL_DIR/install-stamp.json" \
    --commit "$HERMES_COMMIT" \
    --base-version "${HERMES_VERSION#v}" \
    --display-version "${HERMES_VERSION#v}" \
    --distance 0 \
    --source local \
    --update-mechanism external

cat > "$MARKER" <<EOF
{"schemaVersion":2,"version":"$HERMES_VERSION","commit":"$HERMES_COMMIT","payloadManifest":"zaur-runtime-payload.json","payloadManifestSha256":"$PAYLOAD_MANIFEST_SHA256"}
EOF
chmod 0444 "$MARKER"
python3 "$PAYLOAD_SCRIPT" verify \
    --source "$SOURCE_DIR" \
    --destination "$INSTALL_DIR" \
    --version "$HERMES_VERSION" \
    --commit "$HERMES_COMMIT"
[[ -f "$INSTALL_DIR/install-stamp.json" && -x "$INSTALL_DIR/.hermes/bin/hermes" \
    && -x "$HERMES_COMMAND" ]] || {
    printf 'Hermes source install did not publish the expected local launchers.\n' >&2
    exit 7
}

BUILD_IN_PROGRESS=false
trap - EXIT
printf 'Prepared Hermes %s (%s) from engine/; no Hermes upstream clone was used.\n' \
    "$HERMES_VERSION" "$HERMES_COMMIT"
