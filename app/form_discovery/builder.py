"""Deterministic interpretation of a raw page scan into a discovery report.

Pure Python; no browser, no I/O, no candidate data, no LLM.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
import re
from urllib.parse import urlparse
from uuid import uuid4

from app.form_discovery.models import (
    ControlType,
    DiscoveredField,
    DiscoveryReport,
    DiscoverySummary,
    FieldIssue,
    FieldOption,
    LabelSource,
    PageIssue,
    PageIssueCode,
    RawControl,
    RawLabelCandidate,
    RawPageScan,
    RequiredEvidence,
    RequiredState,
)

_LABEL_PRECEDENCE: tuple[LabelSource, ...] = (
    "aria_labelledby",
    "aria_label",
    "label_for",
    "label_wrap",
    "fieldset_legend",
    "content",
    "title",
    "placeholder",
)
_TEXT_LIKE = {"text", "email", "tel", "url"}
_BUTTON_TYPES = {"submit", "button", "reset", "image"}
_AMBIGUOUS_CODES = {
    "missing_label",
    "weak_label_source",
    "duplicate_label",
    "not_visible",
    "disabled",
    "no_options",
    "duplicate_option_label",
    "unnamed_radio",
}
_HELPER_CODES = {"aria_hidden_helper", "captcha_response_field"}
_CAPTCHA_RESPONSE_PATTERN = re.compile(r"^(g-recaptcha|h-captcha|cf-turnstile)-response", re.I)
_OTP_PATTERN =re.compile(r"(?<![a-z])otp(?![a-z])|one[_-]?time|verification[_-]?code", re.I)
_LOGIN_PATH_PATTERN = re.compile(r"(?<![a-z])(login|log[_-]in|sign[_-]?in|o?auth)(?![a-z])", re.I)
_OPTIONAL_PATTERN = re.compile(r"\boptional\b", re.I)
# Credential-like text fields (e.g. "Website Password (if applicable)"). A password-type
# input is a blocking gate; this catches text inputs that ask for a credential anyway.
_CREDENTIAL_PATTERN = re.compile(r"pass(word|code|phrase)", re.I)


def new_discovery_id() -> str:
    return f"discovery_{uuid4().hex}"


def failed_report(*, discovery_id: str, requested_url: str, code: PageIssueCode, message: str) -> DiscoveryReport:
    return DiscoveryReport(
        discovery_id=discovery_id,
        requested_url=requested_url,
        final_url=None,
        page_title=None,
        discovered_at=datetime.now(UTC),
        discovery_status="failed",
        issues=[PageIssue(code=code, severity="error", message=message)],
    )


def build_report(scan: RawPageScan, *, discovery_id: str, requested_url: str) -> DiscoveryReport:
    issues = _gate_issues(scan, requested_url)
    if any(issue.severity == "blocking" for issue in issues):
        return _report(scan, discovery_id, requested_url, [], issues)

    fields = _build_fields(scan.controls, discovery_id)
    issues.extend(_structure_issues(scan, fields))
    return _report(scan, discovery_id, requested_url, fields, issues)


# --------------------------------------------------------------------------
# Gates and page-level issues
# --------------------------------------------------------------------------


def _gate_issues(scan: RawPageScan, requested_url: str) -> list[PageIssue]:
    issues: list[PageIssue] = []
    if any(indicator.visible_challenge for indicator in scan.captcha_indicators):
        issues.append(PageIssue(code="captcha_challenge", severity="blocking",
                                message="A visible CAPTCHA challenge is present. Complete it manually; it is never automated."))
    elif scan.captcha_indicators:
        issues.append(PageIssue(code="captcha_present_invisible", severity="warning",
                                message="An invisible CAPTCHA is present. It did not block read-only inspection but may challenge at submission."))

    inputs = [control for control in scan.controls if control.tag == "input"]
    if any(control.type == "password" for control in inputs):
        issues.append(PageIssue(code="password_field", severity="blocking",
                                message="A password field is present. Login and credentials are handled by the user only."))
    if any(_is_otp(control) for control in inputs):
        issues.append(PageIssue(code="otp_field", severity="blocking",
                                message="A one-time-code field is present. OTP entry is handled by the user only."))

    requested, final = urlparse(requested_url), urlparse(scan.final_url)
    if final.scheme in {"http", "https"}:
        if _LOGIN_PATH_PATTERN.search(final.path):
            issues.append(PageIssue(code="login_required", severity="blocking",
                                    message=f"The page path looks like a login page: {final.path}"))
        if (requested.hostname or "").lower() != (final.hostname or "").lower():
            issues.append(PageIssue(code="unexpected_redirect", severity="blocking",
                                    message=f"The page redirected from {requested.hostname} to {final.hostname}."))
    return issues


def _is_otp(control: RawControl) -> bool:
    if (control.autocomplete or "").strip().lower() == "one-time-code":
        return True
    return any(_OTP_PATTERN.search(value or "") for value in (control.name, control.element_id))


def _structure_issues(scan: RawPageScan, fields: list[DiscoveredField]) -> list[PageIssue]:
    issues: list[PageIssue] = []
    answerable = [field for field in fields if field.discovery_status != "informational"]
    if not answerable:
        issues.append(PageIssue(code="no_form_controls", severity="error",
                                message="No answerable form controls were found; the page state is uncertain."))
    if scan.form_count == 0 and answerable:
        issues.append(PageIssue(code="no_form_element", severity="warning",
                                message="Controls were found outside any <form> element."))
    if len({field.form_index for field in answerable if field.form_index is not None}) > 1:
        issues.append(PageIssue(code="multiple_forms", severity="warning",
                                message="Controls belong to more than one form; see each field's form_index."))
    if scan.other_iframe_count:
        issues.append(PageIssue(code="iframes_not_inspected", severity="warning",
                                message=f"{scan.other_iframe_count} iframe(s) were present and not inspected."))
    return issues


# --------------------------------------------------------------------------
# Fields
# --------------------------------------------------------------------------


def _build_fields(controls: list[RawControl], discovery_id: str) -> list[DiscoveredField]:
    checkbox_name_counts = Counter(
        (control.form_index, control.name) for control in controls
        if control.tag == "input" and control.type == "checkbox" and control.name
    )
    units: list[tuple[str, list[RawControl]]] = []
    radio_groups: dict[tuple[int | None, str], list[RawControl]] = {}
    checkbox_groups: dict[tuple[int | None, str], list[RawControl]] = {}

    for control in controls:
        if control.tag == "input" and control.type == "radio" and control.name:
            key = (control.form_index, control.name)
            if key not in radio_groups:
                radio_groups[key] = []
                units.append(("radio_group", radio_groups[key]))
            radio_groups[key].append(control)
        elif control.tag == "input" and control.type == "radio":
            units.append(("unnamed_radio", [control]))
        elif control.tag == "input" and control.type == "checkbox" and checkbox_name_counts[(control.form_index, control.name)] > 1:
            key = (control.form_index, control.name or "")
            if key not in checkbox_groups:
                checkbox_groups[key] = []
                units.append(("checkbox_group", checkbox_groups[key]))
            checkbox_groups[key].append(control)
        else:
            units.append(("single", [control]))

    fields = [_build_field(kind, members, f"field_{discovery_id}_{sequence}", sequence)
              for sequence, (kind, members) in enumerate(units, start=1)]
    _flag_duplicate_labels(fields)
    for field in fields:
        field.discovery_status = _status(field)
    return fields


def _control_type(kind: str, control: RawControl) -> tuple[ControlType, list[FieldIssue]]:
    if control.type in {"workday-phone-type", "workday-full-date", "workday-resume"}:
        return {"workday-phone-type": "select", "workday-full-date": "text", "workday-resume": "file"}[control.type], []
    if kind in {"radio_group", "unnamed_radio"}:
        return "radio_group", []
    if kind == "checkbox_group":
        return "checkbox_group", []
    if control.is_custom:
        return "unsupported", [FieldIssue(code="custom_control",
                                          message=f"Custom '{control.role or control.tag}' control is not supported in V1.")]
    if control.tag == "textarea":
        return "textarea", []
    if control.tag == "select":
        return "select", []
    if control.tag == "button" or (control.tag == "input" and control.type in _BUTTON_TYPES):
        return "button", []
    if control.tag == "input":
        if control.role == "combobox":
            return "combobox", [FieldIssue(code="options_not_accessible",
                                           message="Combobox options are not in the DOM without interaction.")]
        if control.type in _TEXT_LIKE:
            return control.type, []  # type: ignore[return-value]
        if control.type in {"checkbox", "file", "hidden"}:
            return control.type, []  # type: ignore[return-value]
    return "unsupported", [FieldIssue(code="unsupported_control_type",
                                      message=f"Control type '{control.type or control.tag}' is not supported in V1.")]


def _build_field(kind: str, members: list[RawControl], field_id: str, sequence: int) -> DiscoveredField:
    first = members[0]
    control_type, issues = _control_type(kind, first)
    helper = _helper_issue(first, control_type)
    if helper is not None:
        issues.append(helper)
    informational = control_type in {"hidden", "button"} or helper is not None

    candidates = first.group_label_candidates if kind in {"radio_group", "checkbox_group"} else first.label_candidates
    if control_type == "file" and first.group_label_candidates:
        candidates = first.group_label_candidates  # e.g. "Resume/CV" group rather than an "Attach" input label
    if kind == "unnamed_radio":
        candidates = first.group_label_candidates or first.label_candidates
        issues.append(FieldIssue(code="unnamed_radio", message="Radio button has no name, so its group cannot be determined."))
    label, label_source, marker = _pick_label(candidates)

    options: list[FieldOption] = []
    if control_type == "select":
        options = [FieldOption(label=option.label, is_placeholder=option.is_placeholder, disabled=option.disabled)
                   for option in first.options]
        if not [option for option in options if not option.is_placeholder]:
            issues.append(FieldIssue(code="no_options", message="Select has no selectable options."))
    elif kind in {"radio_group", "checkbox_group"}:
        options = [FieldOption(label=_pick_label(member.label_candidates)[0] or "", disabled=member.disabled)
                   for member in members]
    if options:
        if any(not option.label for option in options if not option.is_placeholder):
            issues.append(FieldIssue(code="missing_label", message="At least one option has no label."))
        counts = Counter(option.label.casefold() for option in options if option.label)
        if any(count > 1 for count in counts.values()):
            issues.append(FieldIssue(code="duplicate_option_label", message="Two or more options share the same label."))

    if informational:
        required, evidence = "unknown", "none"
    else:
        required, evidence = _required_state(members, label, marker)
        if label is None:
            issues.append(FieldIssue(code="missing_label", message="No label or accessible name was found."))
        elif label_source == "placeholder":
            issues.append(FieldIssue(code="weak_label_source", message="The only label is placeholder text."))
        if required == "unknown":
            issues.append(FieldIssue(code="required_state_unknown", message="No reliable evidence of required or optional state."))
        elif required == "visually_indicated":
            issues.append(FieldIssue(code="required_visually_indicated",
                                     message="Only a visual asterisk suggests this is required; not treated as required."))

    sensitive = not informational and _is_credential_like(members, candidates)
    if sensitive:
        issues.append(FieldIssue(code="credential_field",
                                 message="Credential-like field. It is never mapped to candidate data or filled; the user handles it manually."))

    visible = any(member.visible for member in members)
    disabled = all(member.disabled for member in members)
    if not informational and not visible:
        issues.append(FieldIssue(code="not_visible", message="The control is not visible."))
    if not informational and disabled:
        issues.append(FieldIssue(code="disabled", message="The control is disabled."))

    return DiscoveredField(
        field_id=field_id,
        sequence=sequence,
        control_type=control_type,
        html_type=first.type,
        label=label,
        label_source=label_source,
        name=first.name,
        element_id=first.element_id if len(members) == 1 else None,
        form_index=first.form_index,
        required=required,
        required_evidence=evidence,
        options=options,
        multiple=first.multiple,
        accept=first.accept,
        visible=visible,
        disabled=disabled,
        discovery_status="supported",  # finalized after duplicate detection
        sensitive=sensitive,
        issues=issues,
    )


def _is_credential_like(members: list[RawControl], candidates: list[RawLabelCandidate]) -> bool:
    """Fail closed: any label evidence, name, or id that mentions a credential marks the field."""
    texts = [candidate.text for candidate in candidates]
    for member in members:
        texts.extend(candidate.text for candidate in member.label_candidates)
        texts.extend([member.name or "", member.element_id or ""])
    return any(_CREDENTIAL_PATTERN.search(text) for text in texts)


def _helper_issue(control: RawControl, control_type: str) -> FieldIssue | None:
    """Identify page-helper controls that are not questions for the user."""
    if control_type in {"hidden", "button"}:
        return None
    if any(_CAPTCHA_RESPONSE_PATTERN.search(value or "") for value in (control.name, control.element_id)):
        return FieldIssue(code="captcha_response_field",
                          message="CAPTCHA response field managed by the CAPTCHA provider; never filled.")
    if control.aria_hidden and (control.tabindex or "").strip() == "-1":
        return FieldIssue(code="aria_hidden_helper",
                          message="Hidden from assistive technology and not focusable; treated as a page helper, not a question.")
    return None


def _is_informational(field: DiscoveredField) -> bool:
    return field.control_type in {"hidden", "button"} or any(issue.code in _HELPER_CODES for issue in field.issues)


def _pick_label(candidates: list[RawLabelCandidate]) -> tuple[str | None, LabelSource, bool]:
    ordered = sorted(candidates, key=lambda candidate: _LABEL_PRECEDENCE.index(candidate.source)
                     if candidate.source in _LABEL_PRECEDENCE else len(_LABEL_PRECEDENCE))
    for candidate in ordered:
        text = re.sub(r"\s+", " ", candidate.text).strip()
        marker = text.startswith("*") or text.endswith("*")
        stripped = text.strip("* ").strip()
        if stripped:
            return stripped, candidate.source, marker
    return None, "none", False


def _required_state(members: list[RawControl], label: str | None, marker: bool) -> tuple[RequiredState, RequiredEvidence]:
    aria_values = {(member.aria_required or "").strip().lower() for member in members}
    aria_values |= {(member.group_aria_required or "").strip().lower() for member in members}
    if any(member.required_attribute for member in members):
        return "required", "required_attribute"
    if "true" in aria_values:
        return "required", "aria_required"
    if "false" in aria_values:
        return "optional", "aria_required_false"
    if label and _OPTIONAL_PATTERN.search(label):
        return "optional", "optional_label"
    if marker:
        return "visually_indicated", "visual_marker"
    return "unknown", "none"


def _flag_duplicate_labels(fields: list[DiscoveredField]) -> None:
    answerable = [field for field in fields if field.label and not _is_informational(field)]
    counts = Counter(field.label.casefold() for field in answerable if field.label)
    for field in answerable:
        if field.label and counts[field.label.casefold()] > 1:
            field.issues.append(FieldIssue(code="duplicate_label", message="Another field has the same label."))


def _status(field: DiscoveredField) -> str:
    if _is_informational(field):
        return "informational"
    if field.sensitive:
        return "restricted"
    if field.control_type in {"unsupported", "combobox"}:
        return "unsupported"
    if any(issue.code in _AMBIGUOUS_CODES for issue in field.issues):
        return "ambiguous"
    return "supported"


# --------------------------------------------------------------------------
# Report assembly
# --------------------------------------------------------------------------


def _report(scan: RawPageScan, discovery_id: str, requested_url: str,
            fields: list[DiscoveredField], issues: list[PageIssue]) -> DiscoveryReport:
    severities = {issue.severity for issue in issues}
    if "blocking" in severities:
        status = "blocked"
    elif "error" in severities:
        status = "failed"
    elif "warning" in severities or any(field.issues for field in fields):
        status = "partial"
    else:
        status = "complete"
    counts = Counter(field.discovery_status for field in fields)
    return DiscoveryReport(
        discovery_id=discovery_id,
        requested_url=requested_url,
        final_url=scan.final_url,
        page_title=scan.title or None,
        discovered_at=datetime.now(UTC),
        discovery_status=status,
        fields=fields,
        issues=issues,
        summary=DiscoverySummary(**{key: counts.get(key, 0) for key in DiscoverySummary.model_fields}),
    )
