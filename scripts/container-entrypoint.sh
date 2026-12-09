#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "$(id -u)" -eq 0 ]]; then
    printf 'Refusing to run ZAUR as root.\n' >&2
    exit 70
fi

: "${HERMES_HOME:=/var/lib/zaur/hermes}"
: "${XDG_STATE_HOME:=${HERMES_HOME}/state}"
: "${ZAUR_CONFIG_FILE:=/var/lib/zaur/config/config.yaml}"
readonly DEFAULT_CONFIG="${ZAUR_DEFAULT_CONFIG_FILE:-/opt/zaur/config/hermes.yaml}"

if [[ "$HERMES_HOME" != "/var/lib/zaur/hermes" || "$XDG_STATE_HOME" != "$HERMES_HOME/state" ]]; then
    printf 'Refusing non-project Hermes or ZAUR state paths.\n' >&2
    exit 75
fi

mkdir -p "$HERMES_HOME" "$XDG_STATE_HOME" "$HERMES_HOME/pending/memory" \
    "$(dirname "$ZAUR_CONFIG_FILE")"
for private_dir in "$HERMES_HOME" "$XDG_STATE_HOME" "$HERMES_HOME/pending" "$HERMES_HOME/pending/memory"; do
    if [[ -L "$private_dir" ]]; then
        printf 'Refusing symlinked private state directory %s.\n' "$private_dir" >&2
        exit 76
    fi
    chmod 0700 "$private_dir"
done
find "$HERMES_HOME/pending" -type f -name '*.json' -exec chmod 0600 -- {} +

preserve_or_create_file() {
    local legacy_path="$1"
    local managed_path="$2"
    local default_path="${3:-}"

    if [[ -L "$legacy_path" ]]; then
        local current_target
        current_target="$(readlink -f "$legacy_path")"
        if [[ "$current_target" == "$(readlink -f "$managed_path")" ]]; then
            return
        fi
        if [[ ! -e "$managed_path" ]]; then
            printf 'Refusing to replace dangling link %s; target %s is missing.\n' \
                "$legacy_path" "$managed_path" >&2
            exit 71
        fi
        local relative_target
        relative_target="$(python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' \
            "$managed_path" "$(dirname "$legacy_path")")"
        ln -sfn "$relative_target" "$legacy_path"
        return
    fi

    if [[ -e "$legacy_path" ]]; then
        if [[ ! -e "$managed_path" ]]; then
            cp -p "$legacy_path" "$managed_path"
        elif ! cmp -s "$legacy_path" "$managed_path"; then
            printf 'Both %s and %s exist and differ; refusing to discard either.\n' \
                "$legacy_path" "$managed_path" >&2
            exit 72
        fi
        if [[ -e "${legacy_path}.zaur-preserved" || -L "${legacy_path}.zaur-preserved" ]]; then
            printf 'A preserved copy already exists at %s; refusing to replace it.\n' \
                "${legacy_path}.zaur-preserved" >&2
            exit 74
        fi
        mv "$legacy_path" "${legacy_path}.zaur-preserved"
    elif [[ ! -e "$managed_path" && -n "$default_path" ]]; then
        install -m 0600 "$default_path" "$managed_path.tmp.$$"
        mv "$managed_path.tmp.$$" "$managed_path"
    elif [[ ! -e "$managed_path" ]]; then
        install -m 0600 /dev/null "$managed_path"
    fi

    local relative_target
    relative_target="$(python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' \
        "$managed_path" "$(dirname "$legacy_path")")"
    ln -s "$relative_target" "$legacy_path"
}

preserve_or_create_file "$HERMES_HOME/config.yaml" "$ZAUR_CONFIG_FILE" "$DEFAULT_CONFIG"
if [[ ! -e "$HERMES_HOME/.env" && ! -L "$HERMES_HOME/.env" ]]; then
    install -m 0600 /dev/null "$HERMES_HOME/.env"
fi

if [[ ! -r "$HERMES_HOME/config.yaml" || ! -r "$HERMES_HOME/.env" ]]; then
    printf 'Hermes config or its empty environment file are not readable by the service user.\n' >&2
    exit 73
fi

if [[ "$#" -eq 0 ]]; then
    set -- hermes gateway run
fi
exec "$@"
