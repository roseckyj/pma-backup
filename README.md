# phpMyAdmin database backup

This container logs into phpMyAdmin over HTTPS, exports one database as SQL,
and runs the export on a cron schedule. It does not require direct MySQL
access from the machine running the container.

## Setup

1. Copy `.env.example` to `.env`.
2. Set `PMA_USERNAME`, `PMA_PASSWORD`, and `DATABASE`.
3. Adjust `CRON_SCHEDULE`, `TZ`, and the retention settings.
4. Start it with:

   ```sh
   docker compose up -d --build
   ```

Backups are written to `./backups`. After each backup the oldest files are
removed so that only the newest `RETENTION_COUNT` backups remain. Set
`RETENTION_COUNT=0` to keep files forever.

Set `RUN_ON_START=true` to create one backup immediately when the container
starts. Scheduled and startup backup progress, success, and failure messages
are available with `docker compose logs -f`.

The login flow must be username/password only. CAPTCHA, two-factor prompts, or
other interactive challenges cannot be completed by an unattended cron job.
