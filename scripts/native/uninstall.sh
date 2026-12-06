#!/usr/bin/env bash
set -Eeuo pipefail

PURGE_DATA=false
while (($#)); do
    case "$1" in
        --purge-data) PURGE_DATA=true; shift ;;
        --help|-h)
            printf 'Usage: zaur native uninstall [--purge-data]\n'
            exit 0
            ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; exit 2 ;;
    esac
done

if [[ "$(uname -s)" != Linux ]]; then
    printf 'Native uninstall is only available on Linux.\n' >&2
    exit 2
fi
if [[ "$(id -u)" -ne 0 ]]; then
    printf 'Run this command through sudo.\n' >&2
    exit 13
fi

printf 'This removes the ZAUR service and program files. Ollama remains installed.\n'
read -r -p 'Type UNINSTALL ZAUR to continue: ' answer
[[ "$answer" == 'UNINSTALL ZAUR' ]] || { printf 'Uninstall cancelled.\n'; exit 1; }

if [[ "$PURGE_DATA" == true ]]; then
    printf 'This also irreversibly removes ZAUR conversations, memory, credentials, config, and backups.\n'
    read -r -p 'Type DELETE ZAUR DATA to continue: ' data_answer
    [[ "$data_answer" == 'DELETE ZAUR DATA' ]] || {
        printf 'Data deletion cancelled; no files were removed.\n' >&2
        exit 1
    }
fi

systemctl disable --now zaur.service 2>/dev/null || true
rm -f /etc/systemd/system/zaur.service
systemctl daemon-reload
if [[ -L /usr/local/bin/zaur ]] && [[ "$(readlink /usr/local/bin/zaur)" == /opt/zaur/current/scripts/zaur ]]; then
    rm -f /usr/local/bin/zaur
fi
rm -rf -- /opt/zaur

if [[ "$PURGE_DATA" == true ]]; then
    rm -rf -- /var/lib/zaur /etc/zaur
    if getent passwd zaur >/dev/null; then
        userdel zaur
    fi
    if getent group zaur >/dev/null; then
        groupdel zaur 2>/dev/null || true
    fi
else
    printf 'State, configuration, credentials, and backups remain under /var/lib/zaur and /etc/zaur.\n'
fi

printf 'ZAUR service and program files removed. Ollama and its models were left untouched.\n'
