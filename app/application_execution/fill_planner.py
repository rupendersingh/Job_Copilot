"""Turn a verified approval and a verified live page into a preview of operations.

Pure Python over typed inputs; no browser calls. The browser layer decides
nothing about candidate facts: every operation here comes from an approved
artifact entry that survived the gate, the live structure check, locator
resolution, value validation and (for uploads) safe file resolution.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.application_execution.approval_gate import VerifiedApproval, ineligibility
from app.application_execution.locator_resolver import ResolvedTarget
from app.application_execution.models import FieldStatus, PlannedAction, SkippedField
from app.application_execution.resume_resolver import ResumeFile, ResumeProblem
from app.field_mapping.normalizer import normalize_label
from app.form_discovery.models import DiscoveredField
from app.mapping_review.corrections import CorrectionInvalidError, validate_correction
from app.mapping_review.models import ApprovedFieldEntry

_TEXT_CONTROLS = {"text", "email", "tel", "url", "textarea"}


@dataclass(frozen=True)
class PlannedOperation:
    """One approved action. ``value`` is internal and never serialized into a view."""

    field_id: str
    label: str | None
    control_type: str
    action: PlannedAction
    value: str
    option_index: int | None = None
    resume: ResumeFile | None = None


@dataclass
class PlanResult:
    operations: list[PlannedOperation]
    skipped: list[SkippedField]


def _skip(field_id: str, field: DiscoveredField, status: FieldStatus, reason: str) -> SkippedField:
    """Results are keyed by the *approved* field id, which is stable across runs (live ids are not)."""
    return SkippedField(field_id=field_id, label=field.label, control_type=field.control_type,
                        status=status, reason=reason)


def plan_operations(
    verified: VerifiedApproval,
    targets: dict[str, ResolvedTarget],
    resumes: dict[str, ResumeFile | ResumeProblem],
) -> PlanResult:
    """``targets`` and ``resumes`` are keyed by approved field id."""
    operations: list[PlannedOperation] = []
    skipped: list[SkippedField] = []
    ordered = sorted(verified.entries(), key=lambda entry: verified.approved_field(entry.field_id).sequence)
    for entry in ordered:
        approved = verified.approved_field(entry.field_id)
        blocked = ineligibility(approved, entry)
        if blocked is not None:
            skipped.append(_skip(entry.field_id, approved, blocked[0], blocked[1]))  # type: ignore[arg-type]
            continue
        target = targets.get(entry.field_id)
        if target is None:
            skipped.append(_skip(entry.field_id, approved, "skipped", "locator_missing"))
            continue
        live = target.field
        if target.problem is not None:
            skipped.append(_skip(entry.field_id, live, "skipped", target.problem))
            continue
        if target.preexisting:
            # The existing value is never exposed; a separate user-reviewed correction is required.
            skipped.append(_skip(entry.field_id, live, "preexisting_value_requires_review", "preexisting_value"))
            continue
        outcome = _operation_for(entry, live, resumes.get(entry.field_id))
        if isinstance(outcome, PlannedOperation):
            operations.append(outcome)
        else:
            skipped.append(_skip(entry.field_id, live, outcome[0], outcome[1]))
    return PlanResult(operations=operations, skipped=skipped)


def _operation_for(entry: ApprovedFieldEntry, live: DiscoveredField,
                   resume: ResumeFile | ResumeProblem | None) -> PlannedOperation | tuple[FieldStatus, str]:
    control, value = live.control_type, entry.approved_value
    if control in _TEXT_CONTROLS:
        try:
            checked = validate_correction(live, value)
        except CorrectionInvalidError:
            return "skipped", "value_invalid"
        return PlannedOperation(entry.field_id, live.label, control, "fill", checked)

    if control in {"select", "radio_group"}:
        try:
            label = validate_correction(live, value)
        except CorrectionInvalidError:
            return "skipped", "option_unavailable"
        if label != value.strip():
            return "skipped", "option_unavailable"
        indexes = [i for i, option in enumerate(live.options)
                   if not option.is_placeholder and not option.disabled and option.label == label]
        if len(indexes) != 1:
            return "skipped", "option_unavailable"
        return PlannedOperation(entry.field_id, live.label, control, "select" if control == "select" else "choose",
                                label, option_index=indexes[0])

    if control == "checkbox_group":
        matches = [i for i, option in enumerate(live.options)
                   if not option.disabled and option.label and normalize_label(option.label) == normalize_label(value)
                   and option.label == value.strip()]
        if len(matches) != 1:
            return "skipped", "option_unavailable"
        return PlannedOperation(entry.field_id, live.label, control, "check", value.strip(), option_index=matches[0])

    if control == "checkbox":
        # A lone checkbox is checked only when the approved value equals its own label exactly.
        if not live.label or live.label != value.strip():
            return "skipped", "option_unavailable"
        return PlannedOperation(entry.field_id, live.label, control, "check", value.strip())

    if control == "file":
        if resume is None:
            return "manual_required", "upload_unsupported"
        if isinstance(resume, ResumeProblem):
            return "manual_required", resume.code
        return PlannedOperation(entry.field_id, live.label, control, "upload", resume.filename, resume=resume)

    return "unsupported", "unsupported_control"
