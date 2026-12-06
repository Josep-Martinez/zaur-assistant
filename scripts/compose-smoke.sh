#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
COMPOSE=(docker compose --project-name zaur --project-directory "$PROJECT_ROOT" \
    --env-file "$PROJECT_ROOT/versions.env" -f "$PROJECT_ROOT/compose.yaml")

failure() {
    printf 'Container smoke check failed: %s\n' "$1" >&2
    "${COMPOSE[@]}" logs --tail=100 >&2 || true
    exit 1
}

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

network="$(docker network inspect zaur_agent_internal --format '{{.Internal}}')"
[[ "$network" == true ]] || failure "agent_internal is not an internal Docker network"

uid="$("${COMPOSE[@]}" exec -T hermes id -u)"
[[ "$uid" == 10001 ]] || failure "Hermes process uses uid $uid"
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
