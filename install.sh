#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
case "$(uname -s)" in
    Darwin) exec /bin/bash "$SCRIPT_DIR/scripts/macos/install.sh" "$@" ;;
    Linux) exec /bin/bash "$SCRIPT_DIR/scripts/native/install.sh" "$@" ;;
    *) printf 'Unsupported operating system: %s\n' "$(uname -s)" >&2; exit 10 ;;
esac
