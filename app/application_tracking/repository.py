"""SQLite persistence for application runs and their event log (Milestone 10).

Tables (same file as ``jobs`` and ``application_submissions``):

* ``application_runs`` — one row per run (one Milestone 8 execution). Holds identity,
  references, the current workflow state, the last reason code and the user's own report.
* ``application_run_events`` — append-only timeline: every workflow transition and every
  user report, with a per-run sequence number. ``run_id`` is a foreign key (enforced).

Rules enforced here:

* The constructor has no side effects; ``initialize()`` is the one explicit startup step
  (schema, then restart recovery). It is idempotent and only called from the FastAPI
  lifespan and from tests, never at import.
* A transition is refused unless it is in ``models.TRANSITIONS``; the run row update and
  the event insert happen in one transaction, so a failure leaves nothing half-written.
* A user report only touches the ``user_report_*`` columns; a technical transition never
  touches them. Technical submission state lives in ``application_submissions`` and is
  never written here.
* Persisted: identifiers, URL without query, company, job title, states, reason codes,
  timestamps and the user's note. Never: form values, candidate data, credentials, HTML.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.application_tracking.models import (
    IN_FLIGHT_STATES,
    RUN_STATES,
    TRANSITIONS,
    USER_REPORT_STATUSES,
    RunEvent,
    RunRecord,
)

_RUN_COLUMNS = ("run_id, application_key, application_url, company, job_title, job_id, review_id, discovery_id, "
                "execution_id, submission_id, previous_run_id, workflow_state, last_reason, created_at, updated_at, "
                "user_report_status, user_report_note, user_reported_at")
_EVENT_COLUMNS = "sequence, kind, from_state, to_state, reason, reference, note, occurred_at"
_STATE_SQL = ", ".join(f"'{state}'" for state in RUN_STATES)
_REPORT_SQL = ", ".join(f"'{status}'" for status in USER_REPORT_STATUSES)


class TrackingStoreError(Exception):
    """The tracking record could not be written safely (missing run, duplicate, bad reference)."""


class IllegalRunTransition(TrackingStoreError):
    """The requested workflow transition is not in ``TRANSITIONS``."""

    def __init__(self, current: str, requested: str) -> None:
        super().__init__(f"Illegal run transition {current} -> {requested}.")
        self.current, self.requested = current, requested


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class TrackingRepository:
    def __init__(self, database_path: Path) -> None:
        """No side effects: neither the file system nor the database is touched here."""
        self._path = Path(database_path)

    # ------------------------------------------------------------- startup

    def initialize(self) -> int:
        """Create the schema if missing (idempotent), then run restart recovery.

        Returns the number of runs marked ``interrupted``. Called by the FastAPI lifespan and by tests."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS application_runs ("
                "run_id TEXT PRIMARY KEY, application_key TEXT NOT NULL, application_url TEXT NOT NULL, "
                "company TEXT, job_title TEXT, job_id TEXT, review_id TEXT NOT NULL, discovery_id TEXT NOT NULL, "
                "execution_id TEXT NOT NULL UNIQUE, submission_id TEXT, previous_run_id TEXT, "
                f"workflow_state TEXT NOT NULL CHECK (workflow_state IN ({_STATE_SQL})), last_reason TEXT, "
                "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
                f"user_report_status TEXT NOT NULL DEFAULT 'not_reported' CHECK (user_report_status IN ({_REPORT_SQL})), "
                "user_report_note TEXT, user_reported_at TEXT)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS application_run_events ("
                "event_id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "run_id TEXT NOT NULL REFERENCES application_runs(run_id), "
                "sequence INTEGER NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('transition', 'user_report')), "
                "from_state TEXT, to_state TEXT, reason TEXT, reference TEXT, note TEXT, occurred_at TEXT NOT NULL, "
                "UNIQUE (run_id, sequence))")
            connection.execute(
                "CREATE INDEX IF NOT EXISTS application_runs_by_application ON application_runs(application_key, created_at)")
        return self.recover_interrupted()

    def recover_interrupted(self) -> int:
        """After a restart every in-flight run is ``interrupted`` (the browser that owned it is gone).

        The technical submission outcome is NOT decided here: Milestone 9's own recovery owns
        ``application_submissions`` and the views read it from there."""
        now = datetime.now(UTC).replace(microsecond=0)
        changed = 0
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT run_id, workflow_state, submission_id FROM application_runs WHERE workflow_state IN ("
                + ", ".join(f"'{s}'" for s in sorted(IN_FLIGHT_STATES)) + ")").fetchall()
            for run_id, state, submission_id in rows:
                self._apply_transition(connection, run_id, state, "interrupted", "process_restart", submission_id, now)
                changed += 1
        return changed

    # -------------------------------------------------------------- writes

    def insert_run(self, record: RunRecord) -> None:
        """Create a run and its first event. One run per execution; a duplicate is refused."""
        if record.workflow_state != "approved":
            raise TrackingStoreError("A run starts in state 'approved'.")
        try:
            with self._connect() as connection:
                connection.execute(
                    f"INSERT INTO application_runs ({_RUN_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (record.run_id, record.application_key, record.application_url, record.company, record.job_title,
                     record.job_id, record.review_id, record.discovery_id, record.execution_id, record.submission_id,
                     record.previous_run_id, record.workflow_state, record.last_reason, _iso(record.created_at),
                     _iso(record.updated_at), record.user_report_status, record.user_report_note,
                     _iso(record.user_reported_at)))
                self._insert_event(connection, record.run_id, "transition", None, "approved", record.last_reason,
                                   record.execution_id, None, record.created_at)
        except sqlite3.IntegrityError as error:
            raise TrackingStoreError(f"The run could not be created ({error}).") from None

    def transition(self, run_id: str, to_state: str, reason: str | None, now: datetime, *,
                   reference: str | None = None, submission_id: str | None = None) -> None:
        """Move a run to ``to_state`` and append the event, atomically. Refuses illegal transitions.

        ``submission_id`` (when given) becomes the run's latest submission reference. The user's
        report columns are never touched."""
        if to_state not in RUN_STATES:
            raise TrackingStoreError(f"Unknown run state '{to_state}'.")
        with self._connect() as connection:
            row = connection.execute("SELECT workflow_state FROM application_runs WHERE run_id=?", (run_id,)).fetchone()
            if row is None:
                raise TrackingStoreError("Unknown run.")
            current = row[0]
            if to_state not in TRANSITIONS[current]:
                raise IllegalRunTransition(current, to_state)
            self._apply_transition(connection, run_id, current, to_state, reason, reference, now,
                                   submission_id=submission_id)

    def record_user_report(self, run_id: str, status: str, note: str, now: datetime) -> None:
        """Store the user's report. Only the ``user_report_*`` columns change; the workflow state does not."""
        if status not in USER_REPORT_STATUSES:
            raise TrackingStoreError(f"Unknown user report status '{status}'.")
        stored_note = note or None
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE application_runs SET user_report_status=?, user_report_note=?, user_reported_at=? WHERE run_id=?",
                (status, stored_note, _iso(now), run_id))
            if cursor.rowcount != 1:
                raise TrackingStoreError("Unknown run.")
            self._insert_event(connection, run_id, "user_report", None, None, status, None, stored_note, now)

    # --------------------------------------------------------------- reads

    def get(self, run_id: str) -> RunRecord | None:
        with self._connect() as connection:
            row = connection.execute(f"SELECT {_RUN_COLUMNS} FROM application_runs WHERE run_id=?", (run_id,)).fetchone()
        return self._record(row) if row else None

    def get_by_execution(self, execution_id: str) -> RunRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_RUN_COLUMNS} FROM application_runs WHERE execution_id=?", (execution_id,)).fetchone()
        return self._record(row) if row else None

    def list_runs(self) -> list[RunRecord]:
        """Every run, most recently updated first."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_RUN_COLUMNS} FROM application_runs ORDER BY updated_at DESC, created_at DESC, rowid DESC"
            ).fetchall()
        return [self._record(row) for row in rows]

    def latest_for_application(self, key: str) -> RunRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_RUN_COLUMNS} FROM application_runs WHERE application_key=? "
                "ORDER BY created_at DESC, rowid DESC LIMIT 1", (key,)).fetchone()
        return self._record(row) if row else None

    def events(self, run_id: str) -> list[RunEvent]:
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_EVENT_COLUMNS} FROM application_run_events WHERE run_id=? ORDER BY sequence", (run_id,)
            ).fetchall()
        return [RunEvent(sequence=r[0], kind=r[1], from_state=r[2], to_state=r[3], reason=r[4], reference=r[5],
                         note=r[6], occurred_at=_parse(r[7])) for r in rows]

    # ------------------------------------------------------------- helpers

    def _apply_transition(self, connection: sqlite3.Connection, run_id: str, current: str, to_state: str,
                          reason: str | None, reference: str | None, now: datetime, *,
                          submission_id: str | None = None) -> None:
        cursor = connection.execute(
            "UPDATE application_runs SET workflow_state=?, last_reason=?, updated_at=?, "
            "submission_id=COALESCE(?, submission_id) WHERE run_id=? AND workflow_state=?",
            (to_state, reason, _iso(now), submission_id, run_id, current))
        if cursor.rowcount != 1:
            raise TrackingStoreError("The run changed concurrently; the transition was not applied.")
        self._insert_event(connection, run_id, "transition", current, to_state, reason, reference, None, now)

    def _insert_event(self, connection: sqlite3.Connection, run_id: str, kind: str, from_state: str | None,
                      to_state: str | None, reason: str | None, reference: str | None, note: str | None,
                      occurred_at: datetime) -> None:
        sequence = connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM application_run_events WHERE run_id=?", (run_id,)).fetchone()[0]
        connection.execute(
            f"INSERT INTO application_run_events (run_id, {_EVENT_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?)",
            (run_id, sequence, kind, from_state, to_state, reason, reference, note, _iso(occurred_at)))

    @staticmethod
    def _record(row: tuple) -> RunRecord:
        return RunRecord(
            run_id=row[0], application_key=row[1], application_url=row[2], company=row[3], job_title=row[4],
            job_id=row[5], review_id=row[6], discovery_id=row[7], execution_id=row[8], submission_id=row[9],
            previous_run_id=row[10], workflow_state=row[11], last_reason=row[12], created_at=_parse(row[13]),
            updated_at=_parse(row[14]), user_report_status=row[15], user_report_note=row[16],
            user_reported_at=_parse(row[17]))

    def _connect(self) -> "_Closing":
        connection = sqlite3.connect(self._path, timeout=10.0)
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA foreign_keys=ON")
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


__all__ = ["IllegalRunTransition", "TrackingRepository", "TrackingStoreError"]


# Milestone 16: independent Workday run persistence.
from typing import Any
from uuid import uuid4
from app.application_tracking.models import UserReportStatus
from app.application_tracking.workday import WorkdayEvent
from app.form_discovery.current_page import DiscoveryBrowserRequest, provider_for_url, safe_url


class WorkdayTracking:
    def __init__(self, path: Path) -> None:
        self._path = path

    def _connect(self) -> _Closing:
        connection = sqlite3.connect(self._path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return _Closing(connection)

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS workday_runs (
                run_id TEXT PRIMARY KEY, application_url TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('active','closed','session_lost','interrupted')),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                user_report TEXT NOT NULL DEFAULT 'not_reported'
                CHECK(user_report IN ('not_reported','reported_submitted','reported_not_submitted')),
                reported_at TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS workday_page_events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL REFERENCES workday_runs(run_id), occurred_at TEXT NOT NULL,
                state TEXT NOT NULL, page_key TEXT, review_id TEXT,
                verified_count INTEGER NOT NULL, manual_count INTEGER NOT NULL)""")
            for row in db.execute("SELECT run_id FROM workday_runs WHERE state='active'").fetchall():
                self._append(db, row["run_id"], WorkdayEvent(state="interrupted"))

    def start(self, url: str) -> str:
        url = DiscoveryBrowserRequest(application_url=url).application_url
        if provider_for_url(url) != "workday":
            raise ValueError("Workday posting required.")
        run_id, now = str(uuid4()), datetime.now(UTC).isoformat()
        with self._connect() as db:
            db.execute("INSERT INTO workday_runs(run_id, application_url, state, created_at, updated_at) "
                       "VALUES(?,?,'active',?,?)", (run_id, safe_url(url), now, now))
            self._append(db, run_id, WorkdayEvent(state="opened"))
        return run_id

    def append(self, run_id: str, event: WorkdayEvent) -> None:
        with self._connect() as db:
            self._append(db, run_id, event)

    def _append(self, db: sqlite3.Connection, run_id: str, event: WorkdayEvent) -> None:
        now = datetime.now(UTC).isoformat()
        state = event.state if event.state in {"closed", "session_lost", "interrupted"} else "active"
        if db.execute("UPDATE workday_runs SET state=?,updated_at=? WHERE run_id=? AND state='active'",
                      (state, now, run_id)).rowcount != 1:
            raise ValueError("Run is no longer active.")
        db.execute("""INSERT INTO workday_page_events
            (run_id,occurred_at,state,page_key,review_id,verified_count,manual_count)
            VALUES(?,?,?,?,?,?,?)""", (run_id, now, event.state, event.page_key, event.review_id,
                                      event.verified_count, event.manual_count))

    def history(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM workday_runs ORDER BY updated_at DESC,run_id")]

    def detail(self, run_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM workday_runs WHERE run_id=?", (run_id,)).fetchone()
            if row is None:
                raise KeyError(run_id)
            return dict(row), [dict(event) for event in db.execute(
                "SELECT * FROM workday_page_events WHERE run_id=? ORDER BY sequence", (run_id,))]

    def report(self, run_id: str, status: UserReportStatus) -> None:
        if status not in {"not_reported", "reported_submitted", "reported_not_submitted"}:
            raise ValueError("Invalid report.")
        with self._connect() as db:
            if db.execute("UPDATE workday_runs SET user_report=?,reported_at=? WHERE run_id=?",
                          (status, datetime.now(UTC).isoformat(), run_id)).rowcount != 1:
                raise KeyError(run_id)
