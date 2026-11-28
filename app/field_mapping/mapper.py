"""Deterministic field mapper: DiscoveryReport + CandidateProfile -> MappingReport.

Pure Python. No browser, no I/O, no logging, no LLM, no persistence. The profile
is read and never modified. Every discovered field receives exactly one result.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from uuid import uuid4

from app.candidate_profile.models import AnswerProvenance, CandidateProfile, ReusableAnswer, VerificationStatus
from app.field_mapping.aliases import SCHEMA_GAP_LABELS, MappingTarget, lookup_target
from app.field_mapping.models import (
    Confidence,
    FieldMappingResult,
    MappingIssue,
    MappingIssueCode,
    MappingReport,
    MappingStatus,
    MappingSummary,
    MatchBasis,
    RestrictedCategory,
    ValueKind,
)
from app.field_mapping.normalizer import normalize_label
from app.field_mapping.safety_rules import classify_restricted
from app.form_discovery.models import DiscoveredField, DiscoveryReport

_NON_FILLABLE = {"combobox", "unsupported", "hidden", "button"}
_CHOICE_CONTROLS = {"select", "radio_group"}
_ANSWER_CONTROLS = {"text", "textarea"}


class MappingInputError(ValueError):
    """Raised when the mapper is given something other than validated contracts."""


def new_mapping_id() -> str:
    return f"mapping_{uuid4().hex}"


def map_fields(report: DiscoveryReport, profile: CandidateProfile) -> MappingReport:
    """Propose a mapping for every field in ``report`` using only ``profile`` facts."""
    if not isinstance(report, DiscoveryReport):
        raise MappingInputError("report must be a validated DiscoveryReport.")
    if not isinstance(profile, CandidateProfile):
        raise MappingInputError("profile must be a validated CandidateProfile.")

    issues: list[MappingIssue] = []
    unusable = report.discovery_status in {"blocked", "failed"}
    if unusable:
        issues.append(MappingIssue(
            code="discovery_not_usable",
            message=f"Discovery status is '{report.discovery_status}'; no field is mapped. Resolve the discovery issues first."))

    answerable = [field for field in report.fields if field.discovery_status != "informational"]
    label_counts = Counter(normalize_label(field.label) for field in answerable if normalize_label(field.label))
    duplicates = {label for label, count in label_counts.items() if count > 1}

    results = [
        _unusable_result(report, field) if unusable else _map_field(report, field, profile, duplicates)
        for field in report.fields
    ]
    return MappingReport(
        mapping_id=new_mapping_id(),
        discovery_id=report.discovery_id,
        mapped_at=datetime.now(UTC),
        mapping_status=_report_status(unusable, results),
        profile_version=profile.profile_version,
        results=results,
        issues=issues,
        summary=_summarize(results),
    )


# --------------------------------------------------------------------------
# Result construction
# --------------------------------------------------------------------------


def _result(
    report: DiscoveryReport,
    field: DiscoveredField,
    status: MappingStatus,
    explanation: str,
    *,
    issues: list[tuple[MappingIssueCode, str]] | None = None,
    safety: str = "standard",
    category: RestrictedCategory | None = None,
    source: str | None = None,
    value: str | None = None,
    value_kind: ValueKind | None = None,
    confidence: Confidence = "none",
    basis: MatchBasis = "none",
    target_id: str | None = None,
) -> FieldMappingResult:
    return FieldMappingResult(
        discovery_id=report.discovery_id,
        field_id=field.field_id,
        field_label=field.label,
        control_type=field.control_type,
        required_status=field.required,
        mapping_status=status,
        candidate_source_path=source,
        proposed_value=value,
        value_kind=value_kind,
        confidence=confidence,
        match_basis=basis,
        normalized_label=normalize_label(field.label),
        target_id=target_id,
        explanation=explanation,
        safety_classification=safety,  # type: ignore[arg-type]
        restricted_category=category,
        manual_required=status not in {"matched", "informational"},
        issues=[MappingIssue(code=code, message=message) for code, message in (issues or [])],
    )


def _manual(report: DiscoveryReport, field: DiscoveredField, code: MappingIssueCode, message: str,
            *, target_id: str | None = None, status: MappingStatus = "manual_required") -> FieldMappingResult:
    return _result(report, field, status, message, issues=[(code, message)], target_id=target_id)


def _unusable_result(report: DiscoveryReport, field: DiscoveredField) -> FieldMappingResult:
    return _manual(report, field, "discovery_not_usable",
                   f"Discovery status is '{report.discovery_status}', so this field is not mapped.")


# --------------------------------------------------------------------------
# Per-field decision (see architecture/field-mapping.md, "Mapping algorithm")
# --------------------------------------------------------------------------


def _map_field(report: DiscoveryReport, field: DiscoveredField, profile: CandidateProfile,
               duplicates: set[str]) -> FieldMappingResult:
    if field.discovery_status == "informational":
        return _result(report, field, "informational",
                       "Not a question for the user (hidden input, button, or page helper); nothing to map.",
                       safety="informational")

    restricted = _restricted_result(report, field)
    if restricted is not None:
        return restricted

    if field.discovery_status == "unsupported" or field.control_type in _NON_FILLABLE:
        return _manual(report, field, "unsupported_control",
                       f"Control type '{field.control_type}' is not supported in V1; this field needs manual handling.",
                       status="unsupported")

    normalized = normalize_label(field.label)
    if not normalized:
        return _manual(report, field, "missing_label", "The field has no usable label, so it cannot be matched.")

    if field.discovery_status == "ambiguous":
        codes = ", ".join(sorted({issue.code for issue in field.issues})) or "none recorded"
        return _manual(report, field, "discovery_ambiguous",
                       f"Discovery could not identify this field reliably (issues: {codes}); handle it manually.")

    if normalized in duplicates:
        return _manual(report, field, "duplicate_label",
                       "Another field has the same label, so the match would be ambiguous.")

    if normalized in SCHEMA_GAP_LABELS:
        return _manual(report, field, "no_profile_field", SCHEMA_GAP_LABELS[normalized])

    found = lookup_target(normalized)
    if found is not None:
        return _map_target(report, field, profile, *found)

    answered = _map_reusable_answer(report, field, profile, normalized)
    if answered is not None:
        return answered

    return _result(report, field, "unmapped",
                   "No approved alias or verified reusable answer matches this label; answer it manually.",
                   issues=[("no_matching_rule", "No registry entry or verified reusable answer matches this label.")])


def _restricted_result(report: DiscoveryReport, field: DiscoveredField) -> FieldMappingResult | None:
    match = classify_restricted(
        label=field.label,
        name=field.name,
        element_id=field.element_id,
        option_labels=[option.label for option in field.options],
    )
    if field.sensitive or field.discovery_status == "restricted":
        category: RestrictedCategory = "credential"
        description, origin = "credentials or authentication", "Milestone 5 marked it credential-like and"
    elif match is not None:
        category, description, origin = match.category, match.description, f"its {match.matched_in} matches"
    else:
        return None
    code: MappingIssueCode = "credential_field" if category == "credential" else "restricted_field"
    message = (f"Restricted ({description}): {origin} the restricted-field rules. "
               "It is never mapped or filled, whatever the control type or profile content; the user answers it manually.")
    return _result(report, field, "restricted", message, issues=[(code, message)],
                   safety="restricted", category=category)


def _map_target(report: DiscoveryReport, field: DiscoveredField, profile: CandidateProfile,
                target: MappingTarget, match_kind: str) -> FieldMappingResult:
    source, value, problem = _resolve_target_value(target, profile)
    if problem is not None or source is None or value is None:
        code, message = problem or ("missing_value", "No profile value is available.")
        return _manual(report, field, code, message, target_id=target.target_id)

    control = field.control_type
    allowed = control in target.controls or (target.choice_ok and control in _CHOICE_CONTROLS)
    if not allowed:
        return _manual(report, field, "incompatible_control",
                       f"Control type '{control}' is not compatible with {target.description} "
                       f"(compatible: {', '.join(sorted(target.controls))}).", target_id=target.target_id)

    value_kind: ValueKind = "artifact_reference" if target.kind == "resume" else "text"
    if control in _CHOICE_CONTROLS:
        option, reason = _exact_option(field, value)
        if option is None:
            return _manual(report, field, "option_mismatch", reason, target_id=target.target_id)
        value, value_kind = option, "option_label"

    basis: MatchBasis = "canonical_label" if match_kind == "canonical_label" else "approved_alias"
    confidence: Confidence = "high" if basis == "canonical_label" else "medium"
    what = "canonical label" if basis == "canonical_label" else "approved alias"
    explanation = (f"Normalized label '{normalize_label(field.label)}' is an exact {what} for {target.description}; "
                   f"source {source}; control '{control}' is compatible.")
    issues: list[tuple[MappingIssueCode, str]] = []
    if target.kind == "resume":
        note = "Only a resume reference is identified. Nothing is uploaded in Milestone 6."
        explanation += " " + note
        issues.append(("artifact_reference_only", note))
    if value_kind == "option_label":
        explanation += " The value equals one available option exactly."
    return _result(report, field, "matched", explanation, issues=issues, source=source, value=value,
                   value_kind=value_kind, confidence=confidence, basis=basis, target_id=target.target_id)


_Problem = tuple[MappingIssueCode, str]


def _resolve_target_value(target: MappingTarget,
                          profile: CandidateProfile) -> tuple[str | None, str | None, _Problem | None]:
    """Return ``(source_path, value, None)`` or ``(None, None, (code, message))``."""
    if target.kind == "scalar":
        value = _walk(profile, target.source_path)
        if not _present(value):
            return None, None, ("missing_value", f"The profile has no value at {target.source_path}; add it to the profile first.")
        return target.source_path, str(value).strip(), None

    if target.kind == "online_profile":
        entries = [(index, entry) for index, entry in enumerate(profile.online_profiles)
                   if normalize_label(entry.label) in target.profile_labels]
        if not entries:
            return None, None, ("missing_value", f"The profile has no online profile labelled for {target.description}.")
        if len({str(entry.url) for _, entry in entries}) > 1:
            return None, None, ("ambiguous_source",
                                f"The profile has several different online profiles for {target.description}; choose one manually.")
        index, entry = entries[0]
        return f"online_profiles[{index}].url", str(entry.url), None

    references = profile.resume_references
    if not references:
        return None, None, ("missing_value", "The profile has no resume reference; add one to the profile first.")
    if len(references) > 1:
        return None, None, ("ambiguous_source", "The profile has several resume references; the user must choose one.")
    if not _present(references[0].label) or not _present(references[0].path):
        return None, None, ("missing_value", "The resume reference is incomplete.")
    return "resume_references[0]", references[0].label.strip(), None


def _map_reusable_answer(report: DiscoveryReport, field: DiscoveredField, profile: CandidateProfile,
                         normalized: str) -> FieldMappingResult | None:
    matching = [(index, answer) for index, answer in enumerate(profile.reusable_answers)
                if normalize_label(answer.question) == normalized]
    if not matching:
        return None
    usable = [(index, answer) for index, answer in matching if _is_usable(answer)]
    if not usable:
        message = ("A reusable answer exists for this question but it is not verified, so it is not proposed. "
                   "Verify it in the profile first.")
        return _manual(report, field, "unverified_answer", message)
    if len({normalize_label(answer.answer) for _, answer in usable}) > 1:
        return _manual(report, field, "ambiguous_source",
                       "Several different verified answers exist for this question; choose one manually.")
    index, answer = usable[0]
    source = f"reusable_answers[{index}].answer"
    control = field.control_type
    if control not in _ANSWER_CONTROLS and control not in _CHOICE_CONTROLS:
        return _manual(report, field, "incompatible_control",
                       f"Control type '{control}' cannot take a reusable text answer.")
    value, value_kind = answer.answer.strip(), "text"
    if not value:
        return _manual(report, field, "missing_value", "The matching reusable answer is blank.")
    if control in _CHOICE_CONTROLS:
        option, reason = _exact_option(field, value)
        if option is None:
            return _manual(report, field, "option_mismatch", reason)
        value, value_kind = option, "option_label"
    explanation = (f"Normalized label '{normalized}' exactly equals the question of a verified reusable answer; "
                   f"source {source}; control '{control}' is compatible.")
    return _result(report, field, "matched", explanation, source=source, value=value, value_kind=value_kind,  # type: ignore[arg-type]
                   confidence="high", basis="reusable_answer", target_id="reusable_answer")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _walk(profile: CandidateProfile, path: str):
    current = profile
    for part in path.split("."):
        current = getattr(current, part, None)
        if current is None:
            return None
    return current


def _present(value: object) -> bool:
    return value is not None and bool(str(value).strip())


def _is_usable(answer: ReusableAnswer) -> bool:
    return (answer.verification_status is VerificationStatus.VERIFIED
            and answer.provenance is not AnswerProvenance.AI_GENERATED
            and _present(answer.answer))


def _exact_option(field: DiscoveredField, value: str) -> tuple[str | None, str]:
    """Return ``(option_label, "")`` for the one option equal to ``value``, else ``(None, reason)``."""
    key = normalize_label(value)
    hits = [option.label for option in field.options
            if not option.is_placeholder and not option.disabled and normalize_label(option.label) == key]
    if len(hits) == 1:
        return hits[0], ""
    if not hits:
        return None, "The profile value does not equal any available option exactly, so no option is proposed."
    return None, "More than one option matches the profile value; choose manually."


def _report_status(unusable: bool, results: list[FieldMappingResult]):
    if unusable:
        return "blocked"
    answerable = [result for result in results if result.mapping_status != "informational"]
    return "complete" if answerable and all(result.mapping_status == "matched" for result in answerable) else "partial"


def _summarize(results: list[FieldMappingResult]) -> MappingSummary:
    counts = Counter(result.mapping_status for result in results)
    return MappingSummary(
        **{key: counts.get(key, 0) for key in MappingSummary.model_fields if key != "required_unresolved"},
        required_unresolved=sum(1 for result in results
                                if result.required_status == "required"
                                and result.mapping_status not in {"matched", "informational"}),
    )
