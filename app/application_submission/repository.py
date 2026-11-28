"""SQLite persistence for submission outcomes and the one-shot duplicate guard.

Duplicate protection lives in the database, not only in memory: a partial UNIQUE
index allows at most one row per application in ``submitting``, ``submitted`` or
``submission_unknown``. Claiming an attempt is a single atomic UPDATE, so a
double click, a repeated callback, two processes or a restart cannot produce a
second attempt. A row left in ``submitting`` by a crash becomes
``submission_unknown`` at the next start; it is never retried.

Persisted: identifiers, company, job title, URL without query, timestamps, state,
evidence type and a safe reference, reason codes, two counts. Never persisted:
form values, protected answers, credentials, cookies, HTML, screenshots.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from app.application_submission.models import LOCKING_STATES, SubmissionRecord

_COLUMNS = ("submission_id, execution_id, review_id, application_key, application_url, company, job_title, state, "
            "created_at, updated_at, attempt_at, finished_at, evidence_type, evidence_ref, reason, "
            "verified_filled_count, manual_attested_count")
_LOCKING_SQL = ", ".join(f"'{state}'" for state in LOCKING_STATES)


class DuplicateSubmissionError(Exception):
    """This application already has a submission attempt that is in flight, done, or unresolved."""

    def __init__(self, state: str | None = None) -> None:
        super().__init__("This application already has a submission that is "
                         f"{state or 'in progress, submitted or unresolved'}; it cannot be submitted again.")
        self.state = state


class SubmissionStoreError(Exception):
    """The submission record could not be updated safely."""


def application_key(url: str) -> str:
    """Stable identifier of one application: host and path of the reviewed URL (query ignored)."""
    parsed = urlparse(url)
    canonical = f"{(parsed.hostname or '').lower()}{parsed.path.rstrip('/')}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SubmissionRepository:
    def __init__(self, database_path: Path) -> None:
        """No side effects: constructing the repository touches neither the file system nor the database.
        ``initialize()`` is the one explicit startup operation (schema, unique index, restart recovery)."""
        self._path = Path(database_path)

    def initialize(self) -> int:
        """Create the schema and the one-shot unique index if missing, then run restart recovery.

        Idempotent. Called by the FastAPI lifespan at application startup and explicitly by tests.
        Returns the number of rows recovered (see ``recover_interrupted``)."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS application_submissions ("
                "submission_id TEXT PRIMARY KEY, execution_id TEXT NOT NULL, review_id TEXT NOT NULL, "
                "application_key TEXT NOT NULL, application_url TEXT NOT NULL, company TEXT, job_title TEXT, "
                "state TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, attempt_at TEXT, "
                "finished_at TEXT, evidence_type TEXT, evidence_ref TEXT, reason TEXT, "
                "verified_filled_count INTEGER NOT NULL DEFAULT 0, manual_attested_count INTEGER NOT NULL DEFAULT 0)")
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS one_locked_submission_per_application "
                f"ON application_submissions(application_key) WHERE state IN ({_LOCKING_SQL})")
        return self.recover_interrupted()

    # ------------------------------------------------------------------ writes

    def insert(self, record: SubmissionRecord) -> None:
        if record.state in LOCKING_STATES:
            raise SubmissionStoreError("A new record cannot start in a locking state.")
        with self._connect() as connection:
            connection.execute(
                f"INSERT INTO application_submissions ({_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (record.submission_id, record.execution_id, record.review_id, record.application_key,
                 record.application_url, record.company, record.job_title, record.state, _iso(record.created_at),
                 _iso(record.updated_at), _iso(record.attempt_at), _iso(record.finished_at), record.evidence_type,
                 record.evidence_ref, record.reason, record.verified_filled_count, record.manual_attested_count))

    def update_state(self, submission_id: str, state: str, now: datetime, *, reason: str | None = None,
                     attested: int | None = None) -> None:
        """Move a record that is NOT yet claimed (awaiting / blocked / failed / cancelled outcomes only)."""
        if state in LOCKING_STATES:
            raise SubmissionStoreError("Locking states are entered only through claim_attempt / finish_attempt.")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE application_submissions SET state=?, updated_at=?, reason=COALESCE(?, reason), "
                "manual_attested_count=COALESCE(?, manual_attested_count), "
                "finished_at=CASE WHEN ? IN ('preparing','ready_for_submission','awaiting_final_confirmation') THEN finished_at ELSE ? END "
                f"WHERE submission_id=? AND state NOT IN ({_LOCKING_SQL})",
                (state, _iso(now), reason, attested, state, _iso(now), submission_id))
            if cursor.rowcount != 1:
                raise SubmissionStoreError("The submission record is locked or missing and cannot be changed.")

    def set_identity(self, submission_id: str, company: str, job_title: str, verified: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE application_submissions SET company=?, job_title=?, verified_filled_count=? "
                f"WHERE submission_id=? AND state NOT IN ({_LOCKING_SQL})", (company, job_title, verified, submission_id))

    def claim_attempt(self, submission_id: str, now: datetime, attested: int) -> None:
        """Atomically enter ``submitting``. Raises ``DuplicateSubmissionError`` if the application is locked
        or this record was already claimed. Must be committed BEFORE the click."""
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "UPDATE application_submissions SET state='submitting', attempt_at=?, updated_at=?, "
                    "manual_attested_count=? WHERE submission_id=? AND state='awaiting_final_confirmation'",
                    (_iso(now), _iso(now), attested, submission_id))
                if cursor.rowcount != 1:
                    raise DuplicateSubmissionError(None)
        except sqlite3.IntegrityError:
            raise DuplicateSubmissionError(None) from None

    def finish_attempt(self, submission_id: str, state: str, now: datetime, *, evidence_type: str | None = None,
                       evidence_ref: str | None = None, reason: str | None = None) -> None:
        """Leave ``submitting``. ``submitted`` is stored only together with positive evidence."""
        if state not in {"submitted", "submission_unknown"}:
            raise SubmissionStoreError("An attempt ends only as submitted or submission_unknown.")
        if state == "submitted" and not evidence_type:
            raise SubmissionStoreError("A submission cannot be recorded as submitted without positive evidence.")
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE application_submissions SET state=?, updated_at=?, finished_at=?, evidence_type=?, "
                "evidence_ref=?, reason=? WHERE submission_id=? AND state='submitting'",
                (state, _iso(now), _iso(now), evidence_type, evidence_ref, reason, submission_id))
            if cursor.rowcount != 1:
                raise SubmissionStoreError("The submission attempt is not in progress.")

    def reconcile(self, submission_id: str, outcome: str, now: datetime) -> None:
        """The user's explicit decision about a ``submission_unknown`` record."""
        if outcome == "submitted":
            sql = ("UPDATE application_submissions SET state='submitted', updated_at=?, finished_at=?, "
                   "evidence_type='user_reconciled', evidence_ref='user_report', reason=NULL "
                   "WHERE submission_id=? AND state='submission_unknown'")
        elif outcome == "not_submitted":
            sql = ("UPDATE application_submissions SET state='not_submitted', updated_at=?, finished_at=?, "
                   "reason='user_reported_not_submitted' WHERE submission_id=? AND state='submission_unknown'")
        else:
            raise SubmissionStoreError("Unknown reconciliation outcome.")
        with self._connect() as connection:
            if connection.execute(sql, (_iso(now), _iso(now), submission_id)).rowcount != 1:
                raise SubmissionStoreError("Only a submission_unknown record can be reconciled.")

    def recover_interrupted(self) -> int:
        """After a crash or restart: ``submitting`` becomes ``submission_unknown`` (never retried) and
        unclaimed in-memory states are cancelled. Returns the number of rows changed."""
        now = _iso(datetime.now(UTC))
        with self._connect() as connection:
            unknown = connection.execute(
                "UPDATE application_submissions SET state='submission_unknown', updated_at=?, finished_at=?, "
                "reason='process_restart' WHERE state='submitting'", (now, now)).rowcount
            cancelled = connection.execute(
                "UPDATE application_submissions SET state='cancelled', updated_at=?, finished_at=?, "
                "reason='process_restart' WHERE state IN ('preparing','ready_for_submission','awaiting_final_confirmation')",
                (now, now)).rowcount
        return unknown + cancelled

    # ------------------------------------------------------------------- reads

    def get(self, submission_id: str) -> SubmissionRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM application_submissions WHERE submission_id=?", (submission_id,)).fetchone()
        return self._record(row) if row else None

    def locking_record(self, key: str) -> SubmissionRecord | None:
        """The record that currently forbids another attempt for this application, if any."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM application_submissions WHERE application_key=? AND state IN ({_LOCKING_SQL})",
                (key,)).fetchone()
        return self._record(row) if row else None

    def list_all(self) -> list[SubmissionRecord]:
        """Every outcome row (read only; used by the Milestone 10 history)."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM application_submissions ORDER BY updated_at DESC, rowid DESC").fetchall()
        return [self._record(row) for row in rows]

    def list_for_application(self, key: str) -> list[SubmissionRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM application_submissions WHERE application_key=? ORDER BY created_at, rowid",
                (key,)).fetchall()
        return [self._record(row) for row in rows]

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def _record(row: tuple) -> SubmissionRecord:
        return SubmissionRecord(
            submission_id=row[0], execution_id=row[1], review_id=row[2], application_key=row[3],
            application_url=row[4], company=row[5], job_title=row[6], state=row[7], created_at=_parse(row[8]),
            updated_at=_parse(row[9]), attempt_at=_parse(row[10]), finished_at=_parse(row[11]),
            evidence_type=row[12], evidence_ref=row[13], reason=row[14], verified_filled_count=row[15],
            manual_attested_count=row[16])

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10.0)
        connection.execute("PRAGMA busy_timeout=10000")
        return _Closing(connection)


class _Closing:
    """``with`` commits or rolls back AND closes (sqlite3's own context manager does not close)."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def __enter__(self) -> sqlite3.Connection:
        return self._connection.__enter__()

    def __exit__(self, *exc) -> None:
        try:
            self._connection.__exit__(*exc)
        finally:
            self._connection.close()
