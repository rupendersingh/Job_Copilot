"""Typed contracts for controlled, human-confirmed form filling (Milestone 8).

Nothing here is persisted. Views never contain candidate values: the user saw
the values in the Milestone 7 review, and the execution views show only field
identifiers, labels, statuses and reason codes (plus a resume *filename*).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.form_discovery.models import ControlType

ExecutionState = Literal[
    "approval_check",
    "page_verification",
    "preview_pending",
    "awaiting_execution_confirmation",
    "filling",
    "verification",
    "completed",
    "partial",
    "blocked",
    "failed",
    "cancelled",
]
TERMINAL_STATES: frozenset[str] = frozenset({"completed", "partial", "blocked", "failed", "cancelled"})

# Every legal transition. Anything else is a programming error (fail closed).
TRANSITIONS: dict[str, frozenset[str]] = {
    "approval_check": frozenset({"page_verification", "blocked", "failed", "cancelled"}),
    "page_verification": frozenset({"preview_pending", "blocked", "failed", "cancelled"}),
    "preview_pending": frozenset({"awaiting_execution_confirmation", "blocked", "failed", "cancelled"}),
    "awaiting_execution_confirmation": frozenset({"filling", "blocked", "failed", "cancelled"}),
    "filling": frozenset({"verification", "partial", "blocked", "failed", "cancelled"}),
    "verification": frozenset({"completed", "partial", "failed", "cancelled"}),
    "completed": frozenset(),
    "partial": frozenset(),
    "blocked": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}

FieldStatus = Literal[
    "planned",  # preview only: will be attempted after confirmation
    "filled_verified",
    "skipped",
    "preexisting_value_requires_review",
    "manual_required",
    "unsupported",
    "restricted",
    "failed",
    "verification_mismatch",
    "not_attempted",  # the operation stopped before this field
]
PlannedAction = Literal["fill", "select", "choose", "check", "upload"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConfirmRequest(_Strict):
    """Explicit, separate confirmations. Both default to refusal."""

    confirm_fill: bool = False
    confirm_upload: bool = False


class PlannedField(_Strict):
    field_id: str
    label: str | None
    control_type: ControlType
    action: PlannedAction
    # Upload only: the filename (never the path) and the destination field label.
    filename: str | None = None


class SkippedField(_Strict):
    field_id: str
    label: str | None
    control_type: ControlType
    status: FieldStatus
    reason: str


class UploadPlan(_Strict):
    field_id: str
    destination_label: str | None
    filename: str
    confirmed: bool = False


class ExecutionPreview(_Strict):
    job_title: str | None
    company: str | None
    page_title: str | None
    application_url: str
    approval_status: Literal["valid"]
    eligible_fields: int
    will_fill: list[PlannedField] = Field(default_factory=list)
    skipped: list[SkippedField] = Field(default_factory=list)
    manual_fields: list[SkippedField] = Field(default_factory=list)
    restricted_fields: list[SkippedField] = Field(default_factory=list)
    preexisting_warnings: list[SkippedField] = Field(default_factory=list)
    upload: UploadPlan | None = None
    page_fingerprint: str


class FieldResult(_Strict):
    field_id: str
    label: str | None
    control_type: ControlType
    status: FieldStatus
    reason: str
    attempted: bool = False


class ExecutionSummary(_Strict):
    attempted: int = 0
    filled_verified: int = 0
    skipped: int = 0
    preexisting: int = 0
    manual_required: int = 0
    unsupported: int = 0
    restricted: int = 0
    failed: int = 0
    verification_mismatch: int = 0
    not_attempted: int = 0


class ExecutionView(_Strict):
    execution_id: str
    state: ExecutionState
    review_id: str
    discovery_id: str
    created_at: datetime
    updated_at: datetime
    message: str
    blocked_reasons: list[str] = Field(default_factory=list)
    preview: ExecutionPreview | None = None
    results: list[FieldResult] = Field(default_factory=list)
    summary: ExecutionSummary | None = None
    # True only when the operation completed and every attempted field is verified.
    all_attempted_verified: bool = False
    browser_open: bool = False
    # Milestone 10: the local history record of this run, when tracking is configured.
    run_id: str | None = None
    submission: str = ("Filling never submits an application. Submission is a separate step that needs its own "
                       "explicit confirmation (Milestone 9).")
