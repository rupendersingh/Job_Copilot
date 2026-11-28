"""Approval gate: the only way a Milestone 7 approval enters the execution package.

It reuses ``MappingReviewService.verify`` (signature, review, expiry, profile and
rules freshness) and never trusts a client flag. It then re-applies the fill
eligibility rules to every approved entry as defence in depth, so even a
service bug upstream cannot make a restricted or unsupported field fillable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from pydantic import ValidationError

from app.field_mapping.safety_rules import classify_restricted
from app.form_discovery.models import DiscoveredField, DiscoveryReport, DiscoveryRequest
from app.mapping_review.models import ApprovalArtifact, ApprovedFieldEntry, VerificationResult
from app.mapping_review.service import ApprovalVerificationError

# Controls this milestone may act on. Anything else stays manual.
FILLABLE_CONTROLS = frozenset(
    {"text", "email", "tel", "url", "textarea", "select", "checkbox", "checkbox_group", "radio_group", "file"})


class ApprovalProvider(Protocol):
    """What the gate needs from the review service (``MappingReviewService`` satisfies it)."""

    def verify(self, artifact: ApprovalArtifact) -> VerificationResult: ...

    def approved_discovery(self, artifact: ApprovalArtifact) -> DiscoveryReport: ...


class ApprovalGateError(Exception):
    """The approval cannot be used. ``reason`` is a stable code; messages never contain values."""

    def __init__(self, reason: str, message: str | None = None) -> None:
        super().__init__(message or f"The approval cannot be used ({reason}).")
        self.reason = reason


@dataclass(frozen=True)
class VerifiedApproval:
    artifact: ApprovalArtifact
    report: DiscoveryReport  # the snapshot the user reviewed
    application_url: str

    def entries(self) -> list[ApprovedFieldEntry]:
        return list(self.artifact.approved_fields)

    def approved_field(self, field_id: str) -> DiscoveredField:
        return next(field for field in self.report.fields if field.field_id == field_id)


def parse_artifact(raw: object) -> ApprovalArtifact:
    """Validate a client-supplied artifact. A missing or malformed one is rejected."""
    if raw is None:
        raise ApprovalGateError("missing_artifact", "An approval artifact is required.")
    try:
        return raw if isinstance(raw, ApprovalArtifact) else ApprovalArtifact.model_validate(raw)
    except ValidationError:
        raise ApprovalGateError("artifact_malformed", "The approval artifact is malformed.") from None


def check_application_url(url: str | None) -> str:
    """Return ``url`` if it is an allowed Greenhouse application URL, else raise."""
    try:
        return DiscoveryRequest(application_url=url or "").application_url
    except ValidationError:
        raise ApprovalGateError("url_not_allowed", "The reviewed application URL is not an allowed Greenhouse URL.") from None


def verify_approval(provider: ApprovalProvider, raw_artifact: object) -> VerifiedApproval:
    """Verify an artifact end to end and return the approved snapshot, or raise ``ApprovalGateError``."""
    artifact = parse_artifact(raw_artifact)
    try:
        provider.verify(artifact)
        report = provider.approved_discovery(artifact)
    except ApprovalVerificationError as error:
        raise ApprovalGateError(error.reason, f"Approval verification failed: {error.reason}. Run a new review.") from None

    if report.discovery_id != artifact.discovery_id or report.discovery_status in {"blocked", "failed"}:
        raise ApprovalGateError("snapshot_inconsistent", "The approved discovery snapshot is not usable.")
    if artifact.total_fields != len(report.fields):
        raise ApprovalGateError("snapshot_inconsistent", "The approval does not account for the approved discovery.")
    if not artifact.approved_fields:
        raise ApprovalGateError("no_approved_fields", "The approval contains no approved field; there is nothing to fill.")
    url = check_application_url(report.requested_url)

    by_id = {field.field_id: field for field in report.fields}
    seen: set[str] = set()
    for entry in artifact.approved_fields:
        if entry.field_id in seen or entry.field_id not in by_id:
            raise ApprovalGateError("snapshot_inconsistent", "An approved field is not part of the approved discovery.")
        seen.add(entry.field_id)
    return VerifiedApproval(artifact=artifact, report=report, application_url=url)


def ineligibility(field: DiscoveredField, entry: ApprovedFieldEntry) -> tuple[str, str] | None:
    """Return ``(status, reason)`` if this approved entry must NOT be filled, else ``None``.

    Re-applies, independently of the review service, the restricted, unsupported
    and value rules. Restricted wins over everything else.
    """
    restricted = classify_restricted(
        label=field.label, name=field.name, element_id=field.element_id,
        option_labels=[option.label for option in field.options])
    if field.sensitive or field.discovery_status == "restricted" or restricted is not None:
        return "restricted", "restricted_field"
    if field.discovery_status != "supported" or field.control_type not in FILLABLE_CONTROLS:
        return "unsupported", "unsupported_control"
    if entry.control_type != field.control_type:
        return "skipped", "control_incompatible"
    if not entry.approved_value or not entry.approved_value.strip():
        return "skipped", "value_invalid"
    return None


__all__ = [
    "ApprovalGateError",
    "ApprovalProvider",
    "ApprovalVerificationError",
    "FILLABLE_CONTROLS",
    "VerifiedApproval",
    "check_application_url",
    "ineligibility",
    "parse_artifact",
    "verify_approval",
]
