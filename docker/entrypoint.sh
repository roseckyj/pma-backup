#!/bin/sh
set -eu

: "${CRON_SCHEDULE:?CRON_SCHEDULE is required}"

if [ -n "${TZ:-}" ] && [ -f "/usr/share/zoneinfo/$TZ" ]; then
    ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime
    printf '%s\n' "$TZ" > /etc/timezone
fi

printf '%s\n' "$CRON_SCHEDULE flock -n /tmp/pma-backup.lock python /app/backup.py" > /etc/cron.d/pma-backup
chmod 0644 /etc/cron.d/pma-backup
touch /var/log/pma-backup.log

if [ "${RUN_ON_START:-false}" = "true" ]; then
    flock -n /tmp/pma-backup.lock python /app/backup.py
fi

exec cron -f
