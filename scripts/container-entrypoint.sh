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

if [[ "${HERMES_RUNTIME_PROFILE:-}" == "zaur-locked" ]]; then
    : "${HERMES_RUNTIME_ROOT:=/opt/zaur/hermes-runtime}"
    if [[ "$HERMES_RUNTIME_ROOT" != "/opt/zaur/hermes-runtime" ]]; then
        printf 'Refusing an unexpected locked runtime root.\n' >&2
        exit 77
    fi
    for runtime_dir in tools installs; do
        local_path="$HERMES_HOME/$runtime_dir"
        runtime_path="$HERMES_RUNTIME_ROOT/$runtime_dir"
        if [[ ! -d "$runtime_path" || -L "$runtime_path" ]]; then
            printf 'Locked runtime directory %s is missing or unsafe.\n' "$runtime_path" >&2
            exit 78
        fi
        if [[ -L "$local_path" ]]; then
            if [[ "$(readlink -f "$local_path")" != "$(readlink -f "$runtime_path")" ]]; then
                printf 'Refusing an unexpected runtime link at %s.\n' "$local_path" >&2
                exit 79
            fi
        elif [[ -e "$local_path" ]]; then
            printf 'Refusing automatic migration of existing Hermes runtime data at %s.\n' "$local_path" >&2
            exit 80
        else
            ln -s "$runtime_path" "$local_path"
        fi
    done
    for runtime_install in "$HERMES_RUNTIME_ROOT"/installs/*; do
        if [[ ! -d "$runtime_install" || -L "$runtime_install" ]]; then
            printf 'Locked runtime install entry is missing or unsafe.\n' >&2
            exit 82
        fi
        runtime_install_key="${runtime_install##*/}"
        if [[ ! "$runtime_install_key" =~ ^[0-9a-f]{16}$ ]]; then
            printf 'Locked runtime install key is invalid.\n' >&2
            exit 83
        fi
        runtime_state="$HERMES_HOME/runtime-state/installs/$runtime_install_key"
        if [[ -L "$HERMES_HOME/runtime-state" || -L "$HERMES_HOME/runtime-state/installs" || -L "$runtime_state" ]]; then
            printf 'Refusing symlinked Hermes runtime state.\n' >&2
            exit 84
        fi
        install -d -m 0700 "$runtime_state/locks" "$runtime_state/leases"
        prepare_lock="$runtime_state/pm-runtime-prepare.lock"
        if [[ ! -e "$prepare_lock" ]]; then
            install -m 0600 /dev/null "$prepare_lock"
        elif [[ -L "$prepare_lock" || ! -f "$prepare_lock" ]]; then
            printf 'Refusing an unsafe Hermes PM prepare lock.\n' >&2
            exit 85
        fi
    done
elif [[ -n "${HERMES_RUNTIME_PROFILE:-}" || -n "${HERMES_RUNTIME_ROOT:-}" ]]; then
    printf 'Refusing an unsupported Hermes runtime profile.\n' >&2
    exit 81
fi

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
