"""Typed contracts for local application tracking (Milestone 10).

One *application run* is one Milestone 8 execution (started from a verified approval)
together with the Milestone 9 submission reviews made from it. The run keeps a
persisted *workflow state* and an append-only event log. Two things are kept apart
on purpose:

* **Technical state** is decided by JobCopilot from its own evidence: the run's
  workflow state (this module) and the submission row written by Milestone 9
  (``application_submissions``). The submission row is never copied into the run; it
  is read by ``submission_id`` when a view is built, so there is one source of truth.
* **User-reported status** is what the user explicitly tells JobCopilot
  (``not_reported | reported_submitted | reported_not_submitted``). It never changes
  a technical state and is never inferred from one.

Nothing here carries candidate values, form values, credentials or page content.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RunState = Literal[
    # Milestone 8 (controlled filling)
    "approved",  # the run was opened from a verified approval artifact
    "page_verification",
    "awaiting_fill_confirmation",
    "filling",
    "verification",
    "filled",  # every attempted field filled and read back; the window is left open for the user
    "partially_filled",  # something failed or was cancelled after at least one field; not submittable
    "blocked",  # a gate or a page mismatch; nothing (more) was filled
    "failed",  # a technical failure during the fill
    "cancelled",  # the user (or a newer operation) stopped the fill
    # Milestone 9 (controlled submission)
    "submission_review",  # a final review is being prepared from the filled page
    "awaiting_final_confirmation",  # the final review is on screen; nothing has been clicked
    "submission_confirmed",  # the user confirmed; final re-check and at most one click
    "submitted",  # the submission row holds positive evidence (or the user's reconciliation)
    "submission_unknown",  # the click may have happened; the portal did not confirm. Never retried.
    "not_submitted",  # the user reconciled an unknown result as not submitted (Milestone 9 mechanism)
    "submission_blocked",  # a pre-submission gate failed; nothing was clicked; the window may stay open
    "submission_failed",  # a technical fault before the click; nothing was clicked
    "submission_cancelled",  # the review was cancelled or superseded before the click
    # Restart recovery
    "interrupted",  # the process ended while the run was in flight; the browser is gone
]

RUN_STATES: tuple[str, ...] = RunState.__args__  # type: ignore[attr-defined]

# States that can only hold while the process that owns the browser is alive.
IN_FLIGHT_STATES: frozenset[str] = frozenset({
    "approved", "page_verification", "awaiting_fill_confirmation", "filling", "verification",
    "submission_review", "awaiting_final_confirmation", "submission_confirmed",
})
# States from which nothing more can happen to the run through JobCopilot (a user report is still possible).
# ``interrupted`` is not terminal since Milestone 11: when the interruption left a ``submission_unknown``
# row, the user's Milestone 9 reconciliation of that row still moves the run to ``submitted`` or ``not_submitted``.
TERMINAL_STATES: frozenset[str] = frozenset({
    "partially_filled", "blocked", "failed", "cancelled", "submitted", "not_submitted", "submission_failed",
})
# Outcomes the user may want to review after the fact (Milestone 10.4).
REVIEWABLE_OUTCOMES: frozenset[str] = frozenset({
    "blocked", "failed", "cancelled", "partially_filled", "submission_blocked", "submission_failed",
    "submission_cancelled", "submission_unknown", "interrupted",
})

# Every legal transition. Anything else is refused (fail closed). ``interrupted`` is reachable from every
# in-flight state, but only by restart recovery (see ``TrackingRepository.recover_interrupted``).
TRANSITIONS: dict[str, frozenset[str]] = {
    "approved": frozenset({"page_verification", "blocked", "failed", "cancelled"}),
    "page_verification": frozenset({"awaiting_fill_confirmation", "blocked", "failed", "cancelled"}),
    "awaiting_fill_confirmation": frozenset({"filling", "blocked", "failed", "cancelled"}),
    "filling": frozenset({"verification", "partially_filled", "blocked", "failed", "cancelled"}),
    "verification": frozenset({"filled", "partially_filled", "failed", "cancelled"}),
    "filled": frozenset({"submission_review"}),
    "partially_filled": frozenset(),
    "blocked": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
    "submission_review": frozenset({"awaiting_final_confirmation", "submission_blocked", "submission_failed",
                                    "submission_cancelled"}),
    "awaiting_final_confirmation": frozenset({"submission_confirmed", "submission_blocked", "submission_failed",
                                              "submission_cancelled"}),
    "submission_confirmed": frozenset({"submitted", "submission_unknown", "submission_blocked", "submission_failed"}),
    "submitted": frozenset(),
    "submission_unknown": frozenset({"submitted", "not_submitted"}),  # only through Milestone 9 reconciliation
    "not_submitted": frozenset(),
    "submission_blocked": frozenset({"submission_review"}),  # the user handled the gate and re-checked
    "submission_failed": frozenset(),
    "submission_cancelled": frozenset({"submission_review"}),  # superseded while the window stayed open
    # Milestone 11: only through the user's Milestone 9 reconciliation of the attempt that was interrupted.
    "interrupted": frozenset({"submitted", "not_submitted"}),
}

UserReportStatus = Literal["not_reported", "reported_submitted", "reported_not_submitted"]
USER_REPORT_STATUSES: tuple[str, ...] = UserReportStatus.__args__  # type: ignore[attr-defined]
EventKind = Literal["transition", "user_report"]

MAX_NOTE_LENGTH = 500


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserReportRequest(_Strict):
    """What the user tells JobCopilot about the outcome. It is their report, not portal evidence."""

    status: UserReportStatus
    note: str = Field(default="", max_length=MAX_NOTE_LENGTH)

    @field_validator("note")
    @classmethod
    def _printable(cls, value: str) -> str:
        value = value.strip()
        if any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
            raise ValueError("The note must not contain control characters.")
        return value


class RunRecord(_Strict):
    """The persisted run row. No candidate values, form values, credentials or HTML."""

    run_id: str
    application_key: str
    application_url: str  # no query string
    company: str | None = None
    job_title: str | None = None
    job_id: str | None = None  # a job record with the same host and path, when exactly one exists
    review_id: str
    discovery_id: str
    execution_id: str
    submission_id: str | None = None  # the latest Milestone 9 submission made from this run
    previous_run_id: str | None = None  # the most recent earlier run of the same application
    workflow_state: RunState
    last_reason: str | None = None
    created_at: datetime
    updated_at: datetime
    user_report_status: UserReportStatus = "not_reported"
    user_report_note: str | None = None
    user_reported_at: datetime | None = None


class RunEvent(_Strict):
    """One append-only timeline entry: a workflow transition or a user report."""

    sequence: int
    kind: EventKind
    from_state: RunState | None = None
    to_state: RunState | None = None
    reason: str | None = None  # stable reason codes (transition) or the reported status (user report)
    reference: str | None = None  # execution or submission id the entry refers to
    note: str | None = None  # the user's own note (user report only)
    occurred_at: datetime


class TechnicalSubmission(_Strict):
    """Read from ``application_submissions`` at view time; never stored with the run."""

    submission_id: str
    state: str
    known: bool  # False only for ``submission_unknown``
    evidence_type: str | None = None
    evidence_ref: str | None = None
    reason: str | None = None
    attempt_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime


class RunSummary(_Strict):
    run_id: str
    company: str | None
    job_title: str | None
    application_url: str
    job_id: str | None
    created_at: datetime
    updated_at: datetime
    workflow_state: RunState
    last_reason: str | None
    technical_submission: TechnicalSubmission | None  # None: no submission attempt was made from this run
    submission_id: str | None
    submission_record_missing: bool = False  # a submission id is recorded but its row cannot be read
    user_report_status: UserReportStatus
    user_reported_at: datetime | None
    reviewable_outcome: bool  # failed, blocked, cancelled, incomplete or interrupted


class RunDetail(RunSummary):
    application_key: str
    review_id: str
    discovery_id: str
    execution_id: str
    previous_run_id: str | None
    user_report_note: str | None
    terminal: bool
    browser_open: bool  # the execution's browser window is still open in this process (false after a restart)
    events: list[RunEvent] = Field(default_factory=list)


class UntrackedSubmission(_Strict):
    """A Milestone 9 row that no run refers to (written before tracking existed, or while tracking failed)."""

    submission_id: str
    execution_id: str
    company: str | None
    job_title: str | None
    application_url: str
    state: str
    created_at: datetime
    updated_at: datetime


class HistoryView(_Strict):
    runs: list[RunSummary] = Field(default_factory=list)
    untracked_submissions: list[UntrackedSubmission] = Field(default_factory=list)
    tracking_error: str | None = None  # the last tracking write that failed, if any (never hidden)


__all__ = [
    "IN_FLIGHT_STATES",
    "MAX_NOTE_LENGTH",
    "REVIEWABLE_OUTCOMES",
    "RUN_STATES",
    "TERMINAL_STATES",
    "TRANSITIONS",
    "USER_REPORT_STATUSES",
    "HistoryView",
    "RunDetail",
    "RunEvent",
    "RunRecord",
    "RunState",
    "RunSummary",
    "TechnicalSubmission",
    "UntrackedSubmission",
    "UserReportRequest",
    "UserReportStatus",
]
