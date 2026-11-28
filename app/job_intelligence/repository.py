"""Minimal SQLite storage for normalized job records only."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from urllib.parse import urlparse

from app.job_intelligence.models import JobRecord


class JobRepository:
    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS jobs (job_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")

    def save(self, record: JobRecord) -> JobRecord:
        with self._connect() as connection:
            connection.execute("INSERT INTO jobs (job_id, payload) VALUES (?, ?)", (record.job_id, record.model_dump_json()))
        return record

    def get(self, job_id: str) -> JobRecord | None:
        with self._connect() as connection:
            row = connection.execute("SELECT payload FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return JobRecord.model_validate(json.loads(row[0])) if row else None

    def find_by_application_url(self, url: str) -> list[JobRecord]:
        """Job records whose source URL has the same host and path (query ignored). Read only."""
        wanted = _location(url)
        with self._connect() as connection:
            rows = connection.execute("SELECT payload FROM jobs").fetchall()
        records = [JobRecord.model_validate(json.loads(row[0])) for row in rows]
        return [record for record in records if _location(record.source_url) == wanted]

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)


def _location(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    return (parsed.hostname or "").lower(), parsed.path.rstrip("/")
