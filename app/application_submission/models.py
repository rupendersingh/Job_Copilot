"""Typed contracts for controlled application submission (Milestone 9).

Views and the preview contain no candidate values, no protected answers and no
file paths: only labels, counts, statuses and stable reason codes. Only
``SubmissionRecord`` fields are persisted (see ``repository.py``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.form_discovery.models import ControlType

SubmissionState = Literal[
    "preparing",  # internal pre-state: the pre-submission gates are being checked
    "ready_for_submission",  # every pre-submission gate passed; the preview is being built
    "awaiting_final_confirmation",  # the user is looking at the final review screen
    "submitting",  # the user confirmed; final re-check, then at most ONE native click
    "submitted",  # a positive portal signal was observed (or the user reconciled it)
    "blocked",  # a gate failed; nothing was clicked
    "failed_before_submission",  # a technical fault before the click; nothing was clicked
    "submission_unknown",  # the click may have happened but success is not evidenced; never retried
    "cancelled",
    "not_submitted",  # the user reconciled a submission_unknown as "not submitted"
]
TERMINAL_STATES: frozenset[str] = frozenset(
    {"submitted", "blocked", "failed_before_submission", "submission_unknown", "cancelled", "not_submitted"})
# A persisted application in one of these states can never be submitted again by this system.
LOCKING_STATES: tuple[str, ...] = ("submitting", "submitted", "submission_unknown")

TRANSITIONS: dict[str, frozenset[str]] = {
    "preparing": frozenset({"ready_for_submission", "blocked", "failed_before_submission", "cancelled"}),
    "ready_for_submission": frozenset({"awaiting_final_confirmation", "blocked", "failed_before_submission", "cancelled"}),
    "awaiting_final_confirmation": frozenset({"submitting", "blocked", "failed_before_submission", "cancelled"}),
    "submitting": frozenset({"submitted", "submission_unknown", "blocked", "failed_before_submission"}),
    "submitted": frozenset(),
    "blocked": frozenset(),
    "failed_before_submission": frozenset(),
    "submission_unknown": frozenset({"submitted", "not_submitted"}),  # only by explicit user reconciliation
    "cancelled": frozenset(),
    "not_submitted": frozenset(),
}

EvidenceType = Literal["confirmation_text", "confirmation_url", "user_reconciled"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConfirmSubmissionRequest(_Strict):
    """Every flag defaults to refusal. The binding digest ties the confirmation to the exact preview."""

    confirm_reviewed: bool = False
    confirm_target_correct: bool = False
    confirm_submit: bool = False
    binding_digest: str = Field(default="", max_length=128)
    # Stable keys (from the preview) of required fields the user completed themselves.
    attested_manual_fields: list[str] = Field(default_factory=list, max_length=200)


class ReconcileRequest(_Strict):
    outcome: Literal["submitted", "not_submitted"]
    confirm: bool = False


class UnresolvedField(_Strict):
    attest_key: str
    label: str | None
    control_type: ControlType
    reason: str  # restricted | unsupported | ambiguous | manual_or_unmapped | file_attached_by_you


class OutstandingItem(_Strict):
    label: str | None
    control_type: ControlType
    status: str
    reason: str


class SubmissionPreview(_Strict):
    company: str
    job_title: str
    application_url: str  # no query string
    destination: str  # the page (host and path) whose form will be submitted
    form_action_host: str | None = None
    submit_control_label: str
    verified_filled_count: int
    resume_status: str
    unresolved_required: list[UnresolvedField] = Field(default_factory=list)
    outstanding: list[OutstandingItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    page_fingerprint_prefix: str
    binding_digest: str


class SubmissionView(_Strict):
    submission_id: str
    execution_id: str
    review_id: str
    state: SubmissionState
    created_at: datetime
    updated_at: datetime
    message: str
    reasons: list[str] = Field(default_factory=list)
    preview: SubmissionPreview | None = None
    company: str | None = None
    job_title: str | None = None
    application_url: str | None = None
    attempt_at: datetime | None = None
    evidence_type: EvidenceType | None = None
    evidence_ref: str | None = None
    browser_open: bool = False
    manual_attested_count: int = 0


class SubmissionRecord(_Strict):
    """The only thing persisted. No form values, no protected answers, no HTML, no cookies."""

    submission_id: str
    execution_id: str
    review_id: str
    application_key: str
    application_url: str  # no query string
    company: str | None
    job_title: str | None
    state: SubmissionState
    created_at: datetime
    updated_at: datetime
    attempt_at: datetime | None = None
    finished_at: datetime | None = None
    evidence_type: EvidenceType | None = None
    evidence_ref: str | None = None
    reason: str | None = None
    verified_filled_count: int = 0
    manual_attested_count: int = 0
