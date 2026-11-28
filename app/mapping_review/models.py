"""Typed contracts for the transient human review and approval of field mappings.

Nothing here is persisted. A review lives in server memory for a bounded time,
and an approval artifact is only meaningful together with the in-memory review
that issued it and the per-process signing key (see ``service.py``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.field_mapping.models import FieldMappingResult
from app.form_discovery.models import ControlType

# What the user may do. ``reopen`` clears an earlier decision before completion.
DecisionAction = Literal["approve", "reject", "correct", "manual", "reopen"]
# What is recorded for a decision (BLAST.md 5.4 names: approved / rejected / user_corrected).
DecisionKind = Literal["approved", "rejected", "user_corrected", "manual"]
ValueSource = Literal["candidate_profile", "user_provided_for_this_application"]

ReviewStatus = Literal["pending", "partially_reviewed", "complete", "invalidated", "expired"]
InvalidationReason = Literal[
    "superseded",
    "profile_changed",
    "profile_unavailable",
    "mapping_rules_changed",
    "mapping_changed",
    "page_changed",
]

# Per-field review status shown to the user.
FieldReviewStatus = Literal[
    "pending",  # eligible proposal awaiting a decision
    "approved",
    "user_corrected",
    "rejected",
    "manual_chosen",  # user chose to handle an eligible proposal by hand
    "manual_required",  # mapper: needs manual handling (no safe proposal)
    "unmapped",
    "unsupported",
    "restricted",
    "informational",
]
# Page sections, in display order.
ReviewGroup = Literal[
    "proposed", "approved", "rejected", "manual_required", "unmapped", "unsupported", "restricted", "informational"
]

NotApprovedReason = Literal[
    "rejected_by_user",
    "manual_chosen_by_user",
    "manual_required",
    "unmapped",
    "unsupported",
    "restricted",
    "informational",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionRequest(_Strict):
    """A user decision. The server derives everything else; no status is trusted."""

    action: DecisionAction
    value: str | None = Field(default=None, max_length=4_000)


class DecisionRecord(_Strict):
    """One decision, bound to the exact state the user reviewed."""

    review_id: str
    discovery_id: str
    field_id: str
    decision: DecisionKind
    original_result: FieldMappingResult
    original_result_digest: str
    candidate_source_path: str | None = None
    approved_value: str | None = None
    value_source: ValueSource | None = None
    profile_fingerprint: str
    mapping_rules_version: str
    snapshot_digest: str
    decided_at: datetime


class ReviewSummary(_Strict):
    total_fields: int
    eligible: int  # matched proposals that need a decision
    approved: int  # approved as proposed
    corrected: int
    rejected: int
    manual_chosen: int
    pending: int
    manual_required: int  # mapper manual_required (no safe proposal)
    unmapped: int
    unsupported: int
    restricted: int
    informational: int
    ready_to_complete: bool


class FieldReview(_Strict):
    """Everything the review screen shows for one discovered field."""

    field_id: str
    field_label: str | None
    control_type: ControlType
    required_status: str
    review_status: FieldReviewStatus
    group: ReviewGroup
    mapping_status: str
    # Candidate value proposed by the mapper. Always None for restricted fields.
    proposed_value: str | None
    candidate_source_path: str | None
    match_basis: str
    confidence: str
    safety_classification: str
    restricted_category: str | None
    explanation: str
    issue_codes: list[str]
    # Enabled, non-placeholder option labels of a select / radio group (page content, not candidate data).
    option_labels: list[str] = Field(default_factory=list)
    # Value that would be filled later: the proposal if approved, the correction if corrected.
    approved_value: str | None
    value_source: ValueSource | None
    # Actions the server would accept right now. The server re-checks every request.
    allowed_actions: list[DecisionAction]
    decided_at: datetime | None


class ReviewView(_Strict):
    page_label: str | None = None
    review_id: str
    discovery_id: str
    mapping_status: str
    review_status: ReviewStatus
    invalidation_reason: InvalidationReason | None = None
    created_at: datetime
    expires_at: datetime
    profile_version: int | None
    snapshot_digest: str | None
    summary: ReviewSummary | None
    fields: list[FieldReview] = Field(default_factory=list)
    # Present only once the review has been completed and is still valid.
    approval: "ApprovalArtifact | None" = None


class ApprovedFieldEntry(_Strict):
    field_id: str
    field_label: str | None
    control_type: ControlType
    decision: Literal["approved", "user_corrected"]
    approved_value: str
    value_source: ValueSource
    candidate_source_path: str | None
    result_digest: str
    decided_at: datetime


class NotApprovedEntry(_Strict):
    """A field the future filler must NOT fill. No candidate value is included."""

    field_id: str
    field_label: str | None
    control_type: ControlType
    reason: NotApprovedReason


class ApprovalArtifact(_Strict):
    """The verifiable output of a completed review. Intended for a later, separately
    authorized execution milestone; nothing in Milestone 7 consumes it to fill a page.

    ``token`` is an HMAC over every other field, so editing any value, field list,
    digest, or identifier invalidates it.
    """

    artifact_version: Literal[1] = 1
    review_id: str
    discovery_id: str
    snapshot_digest: str
    profile_fingerprint: str
    mapping_rules_version: str
    completed_at: datetime
    expires_at: datetime
    total_fields: int
    approved_fields: list[ApprovedFieldEntry]
    not_approved_fields: list[NotApprovedEntry]
    token: str


VerificationReason = Literal[
    "valid",
    "token_invalid",
    "unknown_review",
    "expired",
    "not_complete",
    "invalidated",
]


class VerificationResult(_Strict):
    valid: bool
    reason: VerificationReason
    review_id: str | None = None
    discovery_id: str | None = None
    checked_at: datetime


ReviewView.model_rebuild()
