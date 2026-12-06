#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
COMPOSE=(docker compose --project-name zaur --project-directory "$PROJECT_ROOT" \
    --env-file "$PROJECT_ROOT/versions.env" -f "$PROJECT_ROOT/compose.yaml")
COMPOSE_PLATFORM="${ZAUR_COMPOSE_PLATFORM:-}"
START_FOR_CI="${ZAUR_COMPOSE_START:-false}"
OVERRIDE_FILE=""

case "$START_FOR_CI" in true|false) ;; *) printf 'ZAUR_COMPOSE_START must be true or false.\n' >&2; exit 2 ;; esac
if [[ -n "$COMPOSE_PLATFORM" ]]; then
    case "$COMPOSE_PLATFORM" in
        linux/amd64|linux/arm64) ;;
        *) printf 'Unsupported Compose smoke platform: %s\n' "$COMPOSE_PLATFORM" >&2; exit 2 ;;
    esac
    OVERRIDE_FILE="$(mktemp "${TMPDIR:-/tmp}/zaur-compose-platform.XXXXXX")"
    printf 'services:\n  llm-gateway:\n    platform: %s\n  hermes:\n    platform: %s\n  backup:\n    platform: %s\n' \
        "$COMPOSE_PLATFORM" "$COMPOSE_PLATFORM" "$COMPOSE_PLATFORM" > "$OVERRIDE_FILE"
    COMPOSE+=(-f "$OVERRIDE_FILE")
fi

cleanup() {
    local status=$?
    if [[ "$START_FOR_CI" == true ]]; then
        if [[ "$status" -ne 0 ]]; then
            "${COMPOSE[@]}" logs --tail=100 >&2 || true
        fi
        "${COMPOSE[@]}" down --volumes --remove-orphans || true
    fi
    [[ -z "$OVERRIDE_FILE" ]] || rm -f -- "$OVERRIDE_FILE"
    exit "$status"
}
trap cleanup EXIT

if [[ "$START_FOR_CI" == true ]]; then
    "${COMPOSE[@]}" up --detach --no-build
fi

failure() {
    printf 'Container smoke check failed: %s\n' "$1" >&2
    "${COMPOSE[@]}" logs --tail=100 >&2 || true
    exit 1
}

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

network="$(docker network inspect zaur_agent_internal --format '{{.Internal}}')"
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

printf 'Docker smoke checks passed: health, non-root, read-only rootfs, no capabilities/ports, internal network, denied host paths, mock inference, and volume persistence.\n'
