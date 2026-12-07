#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
COMPOSE_PLATFORM="${ZAUR_COMPOSE_PLATFORM:-}"
START_FOR_CI="${ZAUR_COMPOSE_START:-false}"
PROJECT_NAME="${ZAUR_COMPOSE_PROJECT:-zaur}"
TEMP_DIR=""
OVERRIDE_FILE=""
COMPOSE_MODEL=""
SMOKE_OWNS_PROJECT=false

case "$START_FOR_CI" in true|false) ;; *) printf 'ZAUR_COMPOSE_START must be true or false.\n' >&2; exit 2 ;; esac
if [[ "$START_FOR_CI" == false ]]; then
    case "$PROJECT_NAME" in
        ''|*[!a-z0-9_-]*|[!a-z0-9]*) printf 'Invalid ZAUR_COMPOSE_PROJECT.\n' >&2; exit 2 ;;
    esac
fi
if [[ -n "$COMPOSE_PLATFORM" ]]; then
    case "$COMPOSE_PLATFORM" in
        linux/amd64|linux/arm64) ;;
        *) printf 'Unsupported Compose smoke platform: %s\n' "$COMPOSE_PLATFORM" >&2; exit 2 ;;
    esac
fi

TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/zaur-compose-smoke.XXXXXX")"
if [[ "$START_FOR_CI" == true ]]; then
    SMOKE_TOKEN="${TEMP_DIR##*/}"
    SMOKE_TOKEN="${SMOKE_TOKEN##*.}"
    SMOKE_TOKEN="$(printf '%s' "$SMOKE_TOKEN" | tr '[:upper:]' '[:lower:]')"
    PROJECT_NAME="zaur-smoke-${SMOKE_TOKEN}"
fi
COMPOSE=(docker compose --project-name "$PROJECT_NAME" --project-directory "$PROJECT_ROOT" \
    --env-file "$PROJECT_ROOT/versions.env" -f "$PROJECT_ROOT/compose.yaml")
COMPOSE_MODEL="$TEMP_DIR/config.json"
if [[ -n "$COMPOSE_PLATFORM" ]]; then
    OVERRIDE_FILE="$TEMP_DIR/platform.yaml"
    COMPOSE+=(-f "$OVERRIDE_FILE")
fi

cleanup() {
    local status=$?
    if [[ "$START_FOR_CI" == true && "$SMOKE_OWNS_PROJECT" == true ]]; then
        if [[ "$status" -ne 0 ]]; then
            "${COMPOSE[@]}" logs --tail=100 >&2 || true
        fi
        "${COMPOSE[@]}" down --volumes --remove-orphans || true
    fi
    [[ -z "$TEMP_DIR" ]] || rm -rf -- "$TEMP_DIR"
    exit "$status"
}
trap cleanup EXIT

if [[ -n "$OVERRIDE_FILE" ]]; then
    printf 'services:\n  llm-gateway:\n    platform: %s\n  hermes:\n    platform: %s\n  backup:\n    platform: %s\n' \
        "$COMPOSE_PLATFORM" "$COMPOSE_PLATFORM" "$COMPOSE_PLATFORM" > "$OVERRIDE_FILE"
fi
"${COMPOSE[@]}" --profile tools config --format json > "$COMPOSE_MODEL"
python3 "$PROJECT_ROOT/scripts/check_compose_resources.py" --config "$COMPOSE_MODEL"

failure() {
    printf 'Container smoke check failed: %s\n' "$1" >&2
    "${COMPOSE[@]}" logs --tail=100 >&2 || true
    exit 1
}

if [[ "$START_FOR_CI" == true ]]; then
    DATA_VOLUME="${PROJECT_NAME}_zaur_data"
    if ! existing_volumes="$(docker volume ls --filter "name=${DATA_VOLUME}" --format '{{.Name}}')"; then
        failure "could not inspect Docker volumes before requesting a fresh smoke volume"
    fi
    if printf '%s\n' "$existing_volumes" | grep -Fxq -- "$DATA_VOLUME"; then
        failure "the generated smoke data volume already exists; refusing to reuse it"
    fi
    # This project name is unique per run. Compose creates a new named volume,
    # which Docker seeds from /var/lib/zaur/hermes in the image on first mount.
    SMOKE_OWNS_PROJECT=true
    "${COMPOSE[@]}" up --detach --no-build
fi

if [[ -n "$COMPOSE_PLATFORM" ]]; then
    case "$COMPOSE_PLATFORM" in
        linux/amd64) expected_machine=x86_64 ;;
        linux/arm64) expected_machine=aarch64 ;;
    esac
    for image in zaur-llm-gateway:dev zaur-hermes:dev zaur-backup:dev; do
        actual_platform="$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image")"
        [[ "$actual_platform" == "$COMPOSE_PLATFORM" ]] || \
            failure "$image was built for $actual_platform, expected $COMPOSE_PLATFORM"
    done
fi

wait_healthy() {
    local service="$1" id status attempt
    id="$("${COMPOSE[@]}" ps -q "$service")"
    [[ -n "$id" ]] || failure "$service container was not created"
    for attempt in {1..90}; do
        status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id")"
        case "$status" in
            healthy) return 0 ;;
            unhealthy|exited|dead) failure "$service entered state $status" ;;
        esac
        sleep 2
    done
    failure "$service did not become healthy (last state: $status)"
}

for service in llm-gateway hermes; do
    wait_healthy "$service"
    id="$("${COMPOSE[@]}" ps -q "$service")"
    docker inspect --format '{{json .HostConfig}}' "$id" | \
        python3 "$PROJECT_ROOT/scripts/check_compose_resources.py" \
            --config "$COMPOSE_MODEL" --service "$service" --runtime-host-config || \
        failure "$service does not enforce its configured memory, CPU, and PID limits"
    user="$(docker inspect --format '{{.Config.User}}' "$id")"
    [[ "$user" == "10001:10001" ]] || failure "$service runs as $user"
    readonly="$(docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$id")"
    [[ "$readonly" == true ]] || failure "$service root filesystem is writable"
    caps="$(docker inspect --format '{{json .HostConfig.CapDrop}}' "$id")"
    [[ "$caps" == *'"ALL"'* ]] || failure "$service does not drop every Linux capability"
    bindings="$(docker inspect --format '{{json .HostConfig.PortBindings}}' "$id")"
    [[ "$bindings" == "null" || "$bindings" == "{}" ]] || failure "$service publishes a host port"
    mounts="$(docker inspect --format '{{range .Mounts}}{{println .Destination}}{{end}}' "$id")"
    [[ "$mounts" != *"/var/run/docker.sock"* && "$mounts" != *"/Users"* ]] || \
        failure "$service has a forbidden host mount"
done

gateway_id="$("${COMPOSE[@]}" ps -q llm-gateway)"
hermes_id="$("${COMPOSE[@]}" ps -q hermes)"
hermes_network_mode="$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$hermes_id")"
network_parent="${hermes_network_mode#container:}"
[[ "$hermes_network_mode" == container:* && "${network_parent:0:12}" == "${gateway_id:0:12}" ]] || \
    failure "Hermes does not share the relay's isolated network namespace"

network="$(docker network inspect "${PROJECT_NAME}_agent_internal" --format '{{.Internal}}')"
[[ "$network" == true ]] || failure "agent_internal is not an internal Docker network"

uid="$("${COMPOSE[@]}" exec -T hermes id -u)"
[[ "$uid" == 10001 ]] || failure "Hermes process uses uid $uid"
if [[ -n "$COMPOSE_PLATFORM" ]]; then
    runtime_machine="$("${COMPOSE[@]}" exec -T hermes uname -m)"
    [[ "$runtime_machine" == "$expected_machine" ]] || \
        failure "Hermes runtime reports $runtime_machine, expected $expected_machine"
fi
"${COMPOSE[@]}" exec -T hermes sh -ec \
    'test ! -S /var/run/docker.sock && test ! -e /Users && ! ls /root >/dev/null 2>&1' || \
    failure "Hermes can access a forbidden host path or Docker socket"

"${COMPOSE[@]}" exec -T hermes sh -ec \
    'test ! -e /opt/zaur/engine \
        && test -f /opt/hermes-agent/zaur-runtime-payload.json \
        && test ! -e /opt/hermes-agent/apps/desktop \
        && test ! -e /opt/hermes-agent/apps/shared \
        && test ! -e /opt/hermes-agent/ui-tui \
        && test ! -e /opt/hermes-agent/web \
        && test ! -e /opt/hermes-agent/website' || \
    failure "runtime image contains the vendored source tree or a filtered UI tree"

"${COMPOSE[@]}" exec -T hermes python3 /opt/zaur/scripts/check_hermes_runtime_artifacts.py || \
    failure "Hermes PM tools, install facts, venv, or launchers were not seeded into HERMES_HOME"

output="$("${COMPOSE[@]}" exec -T hermes hermes chat --oneshot -q \
    'Reply with the exact string ZAUR_INFRA_MOCK_OK.')" || failure "Hermes chat through the mock relay failed"
[[ "$output" == *ZAUR_INFRA_MOCK_OK* ]] || failure "mock relay did not return its sentinel"

"${COMPOSE[@]}" exec -T hermes sh -ec \
    'printf synthetic-persistence-check > "$HERMES_HOME/zaur-ci-persistence-check"'
"${COMPOSE[@]}" stop hermes
"${COMPOSE[@]}" rm --force hermes
"${COMPOSE[@]}" up -d --no-build hermes
wait_healthy hermes
"${COMPOSE[@]}" exec -T hermes sh -ec \
    'test "$(cat "$HERMES_HOME/zaur-ci-persistence-check")" = synthetic-persistence-check; rm -f "$HERMES_HOME/zaur-ci-persistence-check"' || \
    failure "Hermes state did not persist across container replacement"

printf 'Docker smoke checks passed: health, non-root, read-only rootfs, no capabilities/ports, finite memory/CPU/PID limits, internal network, denied host paths, mock inference, and volume persistence.\n'
