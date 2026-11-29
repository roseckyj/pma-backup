#!/bin/sh
set -eu

. /run/pma-backup.env

printf '[%s] Backup job started\n' "$(date -Iseconds)"
if flock -n -E 75 /tmp/pma-backup.lock /usr/local/bin/python -u /app/backup.py; then
    exit 0
else
    status=$?
fi

if [ "$status" -eq 75 ]; then
    printf '[%s] Backup skipped: another run is still in progress\n' "$(date -Iseconds)"
    exit 0
fi

printf '[%s] Backup job failed with exit status %s\n' "$(date -Iseconds)" "$status"
exit "$status"
