#!/bin/sh
set -eu

: "${CRON_SCHEDULE:?CRON_SCHEDULE is required}"

if [ -n "${TZ:-}" ] && [ -f "/usr/share/zoneinfo/$TZ" ]; then
    ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime
    printf '%s\n' "$TZ" > /etc/timezone
fi

# Cron starts jobs with a minimal environment, so preserve only the variables
# used by the backup script in a root-readable file for its wrapper.
python - <<'PY'
import os
import shlex

keys = ("DATABASE", "PMA_USERNAME", "PMA_PASSWORD", "PMA_URL", "BACKUP_DIR", "RETENTION_COUNT")
with open("/run/pma-backup.env", "w", encoding="utf-8") as env_file:
    for key in keys:
        if key in os.environ:
            env_file.write(f"export {key}={shlex.quote(os.environ[key])}\n")
os.chmod("/run/pma-backup.env", 0o600)
PY

printf '%s root /app/run-backup.sh >> /proc/1/fd/1 2>&1\n' "$CRON_SCHEDULE" > /etc/cron.d/pma-backup
chmod 0644 /etc/cron.d/pma-backup
printf 'Installed backup schedule: %s (timezone: %s)\n' "$CRON_SCHEDULE" "${TZ:-UTC}"

if [ "${RUN_ON_START:-false}" = "true" ]; then
    printf 'Running requested startup backup\n'
    /app/run-backup.sh
fi

printf 'Starting cron in foreground\n'
exec cron -f
