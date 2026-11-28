"""Application tracking service (Milestone 10).

It records the journey of one application run from the accepted Milestone 8 and 9
services (through small hook methods they call at run start and at every state
transition) and serves the local history. It never starts, retries or restarts any
workflow, never touches a browser, and never writes ``application_submissions``.

Hook methods (``execution_started``, ``execution_state``, ``submission_started``,
``submission_state``) never raise into the calling workflow: a tracking write that
fails must not change what happens in the browser. The failure is kept as
``last_error`` and shown on the history screen, so it is never hidden.

Technical state versus user report
----------------------------------
* The run's workflow state and the submission row are technical: JobCopilot's own
  evidence. A user report never changes them, and a ``submission_unknown`` result stays
  unknown until the user reconciles it through the Milestone 9 mechanism.
* ``report`` stores only the user's statement (status, time, note). It is never
  inferred from a technical state, and nothing technical is inferred from it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import urlparse
from uuid import uuid4

from app.application_execution.page_verifier import job_identity
from app.application_submission.models import SubmissionRecord
from app.application_submission.repository import application_key
from app.application_tracking.models import (
    REVIEWABLE_OUTCOMES,
    TERMINAL_STATES,
    HistoryView,
    RunDetail,
    RunRecord,
    RunSummary,
    TechnicalSubmission,
    UntrackedSubmission,
    UserReportRequest,
)
from app.application_tracking.repository import TrackingRepository, TrackingStoreError
from app.job_intelligence.models import JobRecord

# Milestone 8 execution states -> run workflow states (None: an instantaneous internal step, not recorded).
_EXECUTION_TO_RUN: dict[str, str | None] = {
    "approval_check": None,
    "page_verification": "page_verification",
    "preview_pending": None,
    "awaiting_execution_confirmation": "awaiting_fill_confirmation",
    "filling": "filling",
    "verification": "verification",
    "completed": "filled",
    "partial": "partially_filled",
    "blocked": "blocked",
    "failed": "failed",
    "cancelled": "cancelled",
}
# Milestone 9 submission states -> run workflow states.
_SUBMISSION_TO_RUN: dict[str, str | None] = {
    "preparing": "submission_review",
    "ready_for_submission": None,
    "awaiting_final_confirmation": "awaiting_final_confirmation",
    "submitting": "submission_confirmed",
    "submitted": "submitted",
    "submission_unknown": "submission_unknown",
    "blocked": "submission_blocked",
    "failed_before_submission": "submission_failed",
    "cancelled": "submission_cancelled",
    "not_submitted": "not_submitted",
}
# Reason recorded when the workflow gave no reason code of its own.
_DEFAULT_REASONS: dict[str, str] = {
    "cancelled": "user_cancelled",
    "failed": "fill_failed",
    "partially_filled": "fill_incomplete",
    "filled": "all_attempted_verified",
    "submitted": "portal_evidence",
    "submission_cancelled": "user_cancelled",
    "not_submitted": "user_reconciled",
}


class TrackingError(Exception):
    """Base class for user-facing tracking errors."""


class RunNotFoundError(TrackingError):
    """404."""


class ApplicationTrackingService:
    def __init__(
        self,
        repository: TrackingRepository,
        *,
        submissions: object | None = None,
        job_lookup: Callable[[str], list[JobRecord]] | None = None,
        browser_probe: Callable[[str], bool] | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """``submissions`` is the Milestone 9 repository (read only: ``get`` and ``list_all``);
        ``job_lookup`` finds job records for an application URL; ``browser_probe`` says whether the
        execution's browser is still open in this process."""
        self._repo = repository
        self._submissions = submissions
        self._job_lookup = job_lookup
        self._browser_probe = browser_probe
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.RLock()
        self._last_error: str | None = None

    @property
    def last_error(self) -> str | None:
        return self._last_error

    # ------------------------------------------------- hooks (never raise)

    def execution_started(self, *, execution_id: str, review_id: str, discovery_id: str, application_url: str,
                          page_title: str | None, at: datetime) -> str | None:
        """A Milestone 8 execution was opened from a verified approval. Returns the new run id."""
        with self._lock:
            try:
                return self._start_run(execution_id, review_id, discovery_id, application_url, page_title, at)
            except Exception as error:  # noqa: BLE001 - recorded, never propagated into the workflow
                self._note_error("run start", execution_id, error)
                return None

    def execution_state(self, execution_id: str, state: str, reasons: list[str], at: datetime) -> None:
        """A Milestone 8 execution entered ``state`` (with the workflow's own reason codes)."""
        target = _EXECUTION_TO_RUN.get(state, state)
        if target is None:
            return
        self._record(execution_id, target, reasons, at, reference=execution_id)

    def submission_started(self, execution_id: str, submission_id: str, at: datetime) -> None:
        """A Milestone 9 final review was started from the run's filled page."""
        self._record(execution_id, "submission_review", ["final_review_prepared"], at, reference=submission_id,
                     submission_id=submission_id)

    def submission_state(self, execution_id: str, submission_id: str, state: str, reasons: list[str],
                         at: datetime) -> None:
        """A Milestone 9 submission entered ``state``. The technical outcome itself stays in the submission row."""
        target = _SUBMISSION_TO_RUN.get(state)
        if target is None:
            return
        self._record(execution_id, target, reasons, at, reference=submission_id, submission_id=submission_id)

    # ------------------------------------------------------ user-facing

    def history(self) -> HistoryView:
        runs = self._repo.list_runs()
        rows = self._submission_rows()
        tracked_executions = {run.execution_id for run in runs}
        untracked = [UntrackedSubmission(submission_id=r.submission_id, execution_id=r.execution_id, company=r.company,
                                         job_title=r.job_title, application_url=r.application_url, state=r.state,
                                         created_at=r.created_at, updated_at=r.updated_at)
                     for r in rows.values() if r.execution_id not in tracked_executions]
        untracked.sort(key=lambda u: u.updated_at, reverse=True)
        return HistoryView(runs=[self._summary(run, rows) for run in runs], untracked_submissions=untracked,
                           tracking_error=self._last_error)

    def detail(self, run_id: str) -> RunDetail:
        run = self._repo.get(run_id)
        if run is None:
            raise RunNotFoundError("Application run not found.")
        return self._detail(run)

    def report(self, run_id: str, request: UserReportRequest) -> RunDetail:
        """Store the user's own report of the outcome. Technical states are untouched."""
        with self._lock:
            run = self._repo.get(run_id)
            if run is None:
                raise RunNotFoundError("Application run not found.")
            try:
                self._repo.record_user_report(run_id, request.status, request.note, self._now())
            except TrackingStoreError as error:
                raise TrackingError(str(error)) from error
            return self._detail(self._repo.get(run_id) or run)

    # --------------------------------------------------------- internals

    def _now(self) -> datetime:
        return self._clock().astimezone(UTC).replace(microsecond=0)

    def _note_error(self, step: str, execution_id: str, error: Exception) -> None:
        self._last_error = (f"{self._now().isoformat()}: tracking write failed at {step} for {execution_id} "
                            f"({error.__class__.__name__}: {error})")

    def _start_run(self, execution_id: str, review_id: str, discovery_id: str, application_url: str,
                   page_title: str | None, at: datetime) -> str:
        url = _without_query(application_url)
        key = application_key(url)
        job_title, company = job_identity(page_title)
        job_id = self._matching_job(url)
        previous = self._repo.latest_for_application(key)
        record = RunRecord(
            run_id=f"run_{uuid4().hex}", application_key=key, application_url=url, company=company,
            job_title=job_title, job_id=job_id, review_id=review_id, discovery_id=discovery_id,
            execution_id=execution_id, previous_run_id=previous.run_id if previous else None,
            workflow_state="approved", last_reason="approval_verified", created_at=at, updated_at=at)
        self._repo.insert_run(record)
        return record.run_id

    def _matching_job(self, url: str) -> str | None:
        """Link a job record only when exactly one has the same host and path (evidence, not a guess)."""
        if self._job_lookup is None:
            return None
        try:
            matches = self._job_lookup(url)
        except Exception:  # noqa: BLE001 - a job lookup failure must not stop tracking
            return None
        return matches[0].job_id if len(matches) == 1 else None

    def _record(self, execution_id: str, target: str, reasons: list[str], at: datetime, *, reference: str,
                submission_id: str | None = None) -> None:
        with self._lock:
            try:
                run = self._repo.get_by_execution(execution_id)
                if run is None:
                    raise TrackingStoreError("No run is recorded for this execution.")
                if run.workflow_state == target and submission_id in (None, run.submission_id):
                    return  # the same stage reported twice (for example an internal sub-step)
                reason = ",".join(reasons) if reasons else _DEFAULT_REASONS.get(target)
                self._repo.transition(run.run_id, target, reason, at, reference=reference, submission_id=submission_id)
            except Exception as error:  # noqa: BLE001 - recorded, never propagated into the workflow
                self._note_error(f"transition to {target}", execution_id, error)

    def _submission_rows(self) -> dict[str, SubmissionRecord]:
        if self._submissions is None:
            return {}
        try:
            return {row.submission_id: row for row in self._submissions.list_all()}  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - the history must still render; the detail marks the row missing
            return {}

    def _technical(self, run: RunRecord, rows: dict[str, SubmissionRecord] | None) -> tuple[TechnicalSubmission | None, bool]:
        if run.submission_id is None:
            return None, False
        record: SubmissionRecord | None = None
        if rows is not None and run.submission_id in rows:
            record = rows[run.submission_id]
        elif self._submissions is not None:
            try:
                record = self._submissions.get(run.submission_id)  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                record = None
        if record is None:
            return None, True
        return TechnicalSubmission(
            submission_id=record.submission_id, state=record.state, known=record.state != "submission_unknown",
            evidence_type=record.evidence_type, evidence_ref=record.evidence_ref, reason=record.reason,
            attempt_at=record.attempt_at, finished_at=record.finished_at, updated_at=record.updated_at), False

    def _summary(self, run: RunRecord, rows: dict[str, SubmissionRecord] | None) -> RunSummary:
        technical, missing = self._technical(run, rows)
        return RunSummary(
            run_id=run.run_id, company=run.company, job_title=run.job_title, application_url=run.application_url,
            job_id=run.job_id, created_at=run.created_at, updated_at=run.updated_at,
            workflow_state=run.workflow_state, last_reason=run.last_reason, technical_submission=technical,
            submission_id=run.submission_id, submission_record_missing=missing,
            user_report_status=run.user_report_status, user_reported_at=run.user_reported_at,
            reviewable_outcome=run.workflow_state in REVIEWABLE_OUTCOMES)

    def _detail(self, run: RunRecord) -> RunDetail:
        summary = self._summary(run, None)
        browser_open = False
        if self._browser_probe is not None:
            try:
                browser_open = bool(self._browser_probe(run.execution_id))
            except Exception:  # noqa: BLE001
                browser_open = False
        # An interrupted run is final unless the interrupted attempt left a ``submission_unknown`` row: the
        # user's Milestone 9 reconciliation of that row still moves the run on (Milestone 11).
        pending_reconciliation = (summary.technical_submission is not None and not summary.technical_submission.known)
        terminal = (run.workflow_state in TERMINAL_STATES
                    or (run.workflow_state == "interrupted" and not pending_reconciliation))
        return RunDetail(
            **summary.model_dump(), application_key=run.application_key, review_id=run.review_id,
            discovery_id=run.discovery_id, execution_id=run.execution_id, previous_run_id=run.previous_run_id,
            user_report_note=run.user_report_note, terminal=terminal,
            browser_open=browser_open, events=self._repo.events(run.run_id))


def _without_query(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


__all__ = ["ApplicationTrackingService", "RunNotFoundError", "TrackingError"]
