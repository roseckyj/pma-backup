FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install --no-install-recommends -y cron tzdata util-linux \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backup.py .
COPY docker/entrypoint.sh /entrypoint.sh
COPY docker/run-backup.sh /app/run-backup.sh
RUN chmod 755 /app/backup.py /app/run-backup.sh /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
