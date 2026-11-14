#!/usr/bin/env python3
"""Export a database through a phpMyAdmin web session."""

from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


class BackupError(RuntimeError):
    """Raised when a backup cannot be created."""


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise BackupError(f"Missing required environment variable: {name}")
    return value


def resolve_base_url(session: requests.Session, url: str) -> str:
    response = session.get(url, timeout=30)
    response.raise_for_status()
    match = re.search(
        r'<meta[^>]+http-equiv=["\']refresh["\'][^>]+url=([^"\'>]+)',
        response.text,
        re.IGNORECASE,
    )
    if match:
        return urljoin(response.url, match.group(1))
    return response.url


def form_values(form: BeautifulSoup) -> dict[str, str]:
    values: dict[str, str] = {}
    for element in form.select("input, select, textarea"):
        name = element.get("name")
        if not name or element.has_attr("disabled"):
            continue
        if element.name == "input" and element.get("type") in {"checkbox", "radio"}:
            if not element.has_attr("checked"):
                continue
        if element.name == "select":
            selected = element.select_one("option[selected]") or element.select_one("option")
            value = selected.get("value", "") if selected else ""
        else:
            value = element.get("value", "")
        values[name] = value
    return values


def login(session: requests.Session, base_url: str, username: str, password: str) -> None:
    response = session.get(base_url, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    form = soup.select_one("form.login") or soup.select_one("form[name='login_form']")
    if form is None:
        raise BackupError("Could not find the phpMyAdmin login form")

    data = form_values(form)
    data.update({"pma_username": username, "pma_password": password})
    action = urljoin(response.url, form.get("action", "index.php"))
    result = session.post(action, data=data, timeout=60)
    result.raise_for_status()
    page = result.text.lower()
    if "login_form" in page or "input_username" in page:
        raise BackupError("phpMyAdmin rejected the supplied credentials")


def export_database(session: requests.Session, base_url: str, database: str) -> bytes:
    page = session.get(
        urljoin(base_url, "db_export.php"),
        params={"db": database},
        timeout=60,
    )
    page.raise_for_status()
    soup = BeautifulSoup(page.text, "html.parser")
    form = (
        soup.select_one("form[name='export_form']")
        or soup.select_one("form[name='dump']")
        or soup.select_one("form[action*='export.php']")
    )
    if form is None:
        raise BackupError("Could not find the phpMyAdmin export form")

    data = form_values(form)
    table_select = [
        option.get("value", "")
        for option in form.select_one("select[name='table_select[]']").select("option[selected]")
    ]
    data.update(
        {
            "db": database,
            "export_type": "database",
            "export_method": "quick",
            "format": "sql",
            "table_select[]": table_select,
        }
    )
    action = urljoin(page.url, form.get("action", "db_export.php"))
    method = form.get("method", "post").lower()
    result = session.get(action, params=data, timeout=300) if method == "get" else session.post(
        action, data=data, timeout=300
    )
    result.raise_for_status()
    content = result.content
    if not content or b"<html" in content[:500].lower() or b"login_form" in content[:500]:
        raise BackupError("phpMyAdmin did not return a SQL export")
    if b"-- phpMyAdmin SQL Dump" not in content and b"CREATE TABLE" not in content:
        raise BackupError("The response does not look like a SQL dump")
    return content


def retention_limit(name: str) -> int:
    try:
        value = int(os.getenv(name, "0"))
    except ValueError as exc:
        raise BackupError(f"{name} must be an integer") from exc
    if value < 0:
        raise BackupError(f"{name} must not be negative")
    return value


def prune_backups(directory: Path, database: str) -> None:
    files = sorted(directory.glob(f"{database}-*.sql"), key=lambda path: path.stat().st_mtime, reverse=True)
    periods = {
        "RETENTION_HOURLY": lambda dt: dt.strftime("%Y-%m-%d-%H"),
        "RETENTION_DAILY": lambda dt: dt.strftime("%Y-%m-%d"),
        "RETENTION_MONTHLY": lambda dt: dt.strftime("%Y-%m"),
        "RETENTION_YEARLY": lambda dt: dt.strftime("%Y"),
    }
    for setting, bucket in periods.items():
        limit = retention_limit(setting)
        if not limit:
            continue
        grouped: dict[str, list[Path]] = defaultdict(list)
        for path in files:
            grouped[bucket(datetime.fromtimestamp(path.stat().st_mtime))].append(path)
        for paths in grouped.values():
            for path in paths[limit:]:
                path.unlink()


def main() -> int:
    try:
        database = required_env("DATABASE")
        username = required_env("PMA_USERNAME")
        password = required_env("PMA_PASSWORD")
        base_url = os.getenv("PMA_URL", "https://pma.wedos.net/").strip()
        directory = Path(os.getenv("BACKUP_DIR", "/backups"))
        directory.mkdir(parents=True, exist_ok=True)

        with requests.Session() as session:
            session.headers["User-Agent"] = "pma-backup/1.0"
            resolved_url = resolve_base_url(session, base_url)
            login(session, resolved_url, username, password)
            dump = export_database(session, resolved_url, database)

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        destination = directory / f"{database}-{timestamp}.sql"
        temporary = destination.with_suffix(".sql.tmp")
        temporary.write_bytes(dump)
        temporary.replace(destination)
        prune_backups(directory, database)
        print(f"Created {destination}")
        return 0
    except (BackupError, requests.RequestException, OSError) as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
