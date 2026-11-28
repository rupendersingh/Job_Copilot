"""Typed contracts for transient, read-only Greenhouse form discovery.

Two layers are defined here:

* ``RawPageScan`` and its parts describe the evidence returned by the in-browser
  DOM scan. They never contain control values, hidden-input values, or iframe
  URLs.
* ``DiscoveryReport`` and its parts are the public, deterministic result. It is
  returned to the caller and never persisted.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

# --------------------------------------------------------------------------
# Raw browser evidence (input to the deterministic builder)
# --------------------------------------------------------------------------

LabelSource = Literal[
    "aria_labelledby",
    "aria_label",
    "label_for",
    "label_wrap",
    "fieldset_legend",
    "title",
    "placeholder",
    "content",
    "none",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RawLabelCandidate(_Strict):
    source: LabelSource
    text: str


class RawOption(_Strict):
    label: str
    is_placeholder: bool = False
    disabled: bool = False


class RawControl(_Strict):
    """Evidence for one native form control or custom ARIA control."""

    index: int
    tag: str
    type: str | None = None
    role: str | None = None
    name: str | None = None
    element_id: str | None = None
    form_index: int | None = None
    label_candidates: list[RawLabelCandidate] = Field(default_factory=list)
    group_label_candidates: list[RawLabelCandidate] = Field(default_factory=list)
    group_aria_required: str | None = None
    required_attribute: bool = False
    aria_required: str | None = None
    autocomplete: str | None = None
    aria_hidden: bool = False
    tabindex: str | None = None
    visible: bool = True
    disabled: bool = False
    multiple: bool = False
    accept: str | None = None
    options: list[RawOption] = Field(default_factory=list)
    is_custom: bool = False


class RawCaptchaIndicator(_Strict):
    provider: Literal["recaptcha", "hcaptcha", "turnstile"]
    visible_challenge: bool


class RawPageScan(_Strict):
    title: str
    final_url: str
    form_count: int
    controls: list[RawControl] = Field(default_factory=list)
    captcha_indicators: list[RawCaptchaIndicator] = Field(default_factory=list)
    other_iframe_count: int = 0


# --------------------------------------------------------------------------
# Public discovery report
# --------------------------------------------------------------------------

ControlType = Literal[
    "text",
    "email",
    "tel",
    "url",
    "textarea",
    "select",
    "checkbox",
    "checkbox_group",
    "radio_group",
    "file",
    "hidden",
    "button",
    "combobox",
    "unsupported",
]
RequiredState = Literal["required", "optional", "visually_indicated", "unknown"]
RequiredEvidence = Literal[
    "required_attribute", "aria_required", "aria_required_false", "optional_label", "visual_marker", "none"
]
FieldDiscoveryStatus = Literal["supported", "ambiguous", "unsupported", "informational", "restricted"]
FieldIssueCode = Literal[
    "missing_label",
    "weak_label_source",
    "duplicate_label",
    "not_visible",
    "disabled",
    "required_state_unknown",
    "required_visually_indicated",
    "unsupported_control_type",
    "custom_control",
    "options_not_accessible",
    "no_options",
    "duplicate_option_label",
    "unnamed_radio",
    "aria_hidden_helper",
    "captcha_response_field",
    "credential_field",
]
PageIssueCode = Literal[
    "captcha_challenge",
    "captcha_present_invisible",
    "password_field",
    "otp_field",
    "login_required",
    "unexpected_redirect",
    "no_form_controls",
    "no_form_element",
    "multiple_forms",
    "iframes_not_inspected",
    "navigation_failed",
    "browser_error",
    "inspection_failed",
]
IssueSeverity = Literal["blocking", "error", "warning"]
DiscoveryStatus = Literal["complete", "partial", "blocked", "failed"]


class FieldOption(_Strict):
    label: str
    is_placeholder: bool = False
    disabled: bool = False


class FieldIssue(_Strict):
    code: FieldIssueCode
    message: str


class DiscoveredField(_Strict):
    """One discovered control or control group. No current value is captured."""

    field_id: str
    sequence: int
    control_type: ControlType
    html_type: str | None
    label: str | None
    label_source: LabelSource
    name: str | None
    element_id: str | None
    form_index: int | None
    required: RequiredState
    required_evidence: RequiredEvidence
    options: list[FieldOption] = Field(default_factory=list)
    multiple: bool = False
    accept: str | None = None
    visible: bool
    disabled: bool
    discovery_status: FieldDiscoveryStatus
    # True for credential-like fields (for example "Website Password"). Such a
    # field is never mapped to candidate data and never filled. Its value is not read.
    sensitive: bool = False
    issues: list[FieldIssue] = Field(default_factory=list)


class PageIssue(_Strict):
    code: PageIssueCode
    severity: IssueSeverity
    message: str


class DiscoverySummary(_Strict):
    supported: int = 0
    ambiguous: int = 0
    unsupported: int = 0
    informational: int = 0
    restricted: int = 0


class DiscoveryReport(_Strict):
    """Transient result of one read-only discovery. Never persisted."""

    discovery_id: str
    requested_url: str
    final_url: str | None
    page_title: str | None
    discovered_at: datetime
    discovery_status: DiscoveryStatus
    fields: list[DiscoveredField] = Field(default_factory=list)
    issues: list[PageIssue] = Field(default_factory=list)
    summary: DiscoverySummary = Field(default_factory=DiscoverySummary)


class DiscoveryRequest(_Strict):
    """One user-supplied Greenhouse application URL."""

    application_url: str = Field(min_length=1, max_length=2_048)

    @field_validator("application_url")
    @classmethod
    def require_greenhouse_url(cls, value: str) -> str:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or not host:
            raise ValueError("application_url must be an absolute HTTP(S) URL.")
        if host != "greenhouse.io" and not host.endswith(".greenhouse.io"):
            raise ValueError("application_url must be a greenhouse.io page (V1 supports Greenhouse only).")
        return value
