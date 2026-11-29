"""Validation of user-entered corrections for one application field.

A correction is a value for *this application only*. It is validated against
the discovered control, and it is never written to the candidate profile.
Error messages never echo the submitted value.
"""

from __future__ import annotations

import re
from datetime import date

from pydantic import HttpUrl, TypeAdapter, ValidationError

from app.field_mapping.normalizer import normalize_label
from app.form_discovery.models import DiscoveredField

MAX_TEXT = 255
MAX_TEXTAREA = 4_000
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^\+?[0-9][0-9 ().\-]{4,29}$")
_URL = TypeAdapter(HttpUrl)
# Corrections can be typed only into these controls. File, checkbox, and group
# controls are never corrected by typed text.
CORRECTABLE_CONTROLS = frozenset({"text", "email", "tel", "url", "textarea", "select", "radio_group"})


class CorrectionInvalidError(ValueError):
    """The corrected value is not acceptable for this control. Never echoes the value."""


def _has_control_chars(value: str, *, allow_newlines: bool) -> bool:
    for char in value:
        if char in "\n\r" and allow_newlines:
            continue
        if ord(char) < 32 or ord(char) == 127:
            return True
    return False


def validate_correction(field: DiscoveredField, raw_value: str | None) -> str:
    """Return the value to approve for this application, or raise ``CorrectionInvalidError``."""
    if field.control_type not in CORRECTABLE_CONTROLS:
        raise CorrectionInvalidError(f"A '{field.control_type}' control cannot be corrected with typed text.")
    if raw_value is None or not raw_value.strip():
        raise CorrectionInvalidError("A correction must be a non-blank value.")
    value = raw_value.strip()
    kind = field.control_type
    if field.html_type == "workday-full-date":
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                raise ValueError
            date.fromisoformat(value)
        except ValueError:
            raise CorrectionInvalidError("Use a valid calendar date in YYYY-MM-DD format.") from None
    if _has_control_chars(value, allow_newlines=kind == "textarea"):
        raise CorrectionInvalidError("The correction contains control characters.")
    if len(value) > (MAX_TEXTAREA if kind == "textarea" else MAX_TEXT):
        raise CorrectionInvalidError("The correction is too long for this control.")

    if kind == "email" and not _EMAIL.match(value):
        raise CorrectionInvalidError("The correction is not a valid email address.")
    if kind == "tel" and not _PHONE.match(value):
        raise CorrectionInvalidError("The correction is not a valid phone number.")
    if kind == "url":
        try:
            return str(_URL.validate_python(value))
        except ValidationError:
            raise CorrectionInvalidError("The correction is not a valid http(s) URL.") from None
    if kind in {"select", "radio_group"}:
        return _exact_option(field, value)
    return value


def _exact_option(field: DiscoveredField, value: str) -> str:
    wanted = normalize_label(value)
    usable = [o for o in field.options if not o.is_placeholder and not o.disabled and normalize_label(o.label)]
    matches = [o for o in usable if normalize_label(o.label) == wanted]
    if len(matches) != 1:
        raise CorrectionInvalidError("The correction must equal exactly one enabled option of this control.")
    return matches[0].label
