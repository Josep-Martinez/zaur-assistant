#!/usr/bin/env bash
set -Eeuo pipefail

# Retry only the known Ubuntu mirror-publication race. APT still verifies
# Release signatures and package hashes on every attempt.
readonly max_attempts=3
readonly apt_retries=2

if ! command -v apt-get >/dev/null 2>&1; then
    printf 'apt-get is required but was not found on PATH\n' >&2
    exit 127
fi

log_file=$(mktemp)
cleanup() {
    rm -f -- "$log_file"
}
trap cleanup EXIT

for attempt in $(seq 1 "$max_attempts"); do
    if apt-get update -o "Acquire::Retries=${apt_retries}" >"$log_file" 2>&1; then
        cat -- "$log_file"
        exit 0
    else
        exit_code=$?
    fi

    cat -- "$log_file" >&2
    if ! grep -Fq 'File has unexpected size (' "$log_file" \
        || ! grep -Fq 'Mirror sync in progress?' "$log_file"; then
        printf 'apt-get update failed with a non-retryable error (exit %s)\n' "$exit_code" >&2
        exit "$exit_code"
    fi

    if (( attempt == max_attempts )); then
        printf 'apt-get update still reports an Ubuntu mirror sync race after %s attempts\n' \
            "$max_attempts" >&2
        exit "$exit_code"
    fi

    # Drop only incomplete index downloads; keep valid cached indexes and APT's
    # signature/hash verification behavior intact.
    if [[ -d /var/lib/apt/lists/partial && -w /var/lib/apt/lists/partial ]]; then
        find /var/lib/apt/lists/partial -mindepth 1 -maxdepth 1 -delete
    fi
    delay=$((attempt * 2))
    printf 'retrying apt-get update after a transient mirror sync race (%s/%s) in %ss\n' \
        "$attempt" "$max_attempts" "$delay" >&2
    sleep "$delay"
done

printf 'apt-get update retry loop ended unexpectedly\n' >&2
exit 1
