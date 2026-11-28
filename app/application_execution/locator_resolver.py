"""Resolve a verified live field to exactly one set of Playwright locators.

Selectors are built here, from structural attributes (element id or name) of the
*freshly discovered* live field, never from client input. An id or name must
match a conservative character set, so it cannot break out of the quoted
attribute value; anything else is not located and stays manual. A field is
resolved only if the locator matches exactly the expected number of elements
and they are visible and enabled. Reading state (values, checked) is used only
to detect pre-existing data; it is never reported.

Only read-only Playwright calls are used here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from playwright.sync_api import Locator, Page

from app.form_discovery.models import DiscoveredField

_SAFE_ATTRIBUTE = re.compile(r"^[A-Za-z0-9_\-:.\[\]]{1,200}$")
_TEXT_LIKE = {"text", "email", "tel", "url", "textarea", "select"}
_TAG = {"text": "input", "email": "input", "tel": "input", "url": "input", "textarea": "textarea", "select": "select"}


@dataclass
class ResolvedTarget:
    """A live field plus the locators for it. Used only on the browser worker thread."""

    field: DiscoveredField
    problem: str | None = None  # stable reason code when the field cannot be acted on
    locator: Locator | None = None  # one element (single controls) or all members (groups)
    members: int = 1
    preexisting: bool = False


def selector_for(item: DiscoveredField) -> str | None:
    """Build the CSS selector for a field from its id or name, or ``None`` if it has no safe one."""
    control = item.control_type
    if control in {"radio_group", "checkbox_group"}:
        kind = "radio" if control == "radio_group" else "checkbox"
        if item.name and _SAFE_ATTRIBUTE.match(item.name):
            return f'input[type="{kind}"][name="{item.name}"]'
        return None
    if control in _TEXT_LIKE:
        tag = _TAG[control]
    elif control in {"checkbox", "file"}:
        tag = f'input[type="{control}"]'
    else:
        return None
    if item.element_id and _SAFE_ATTRIBUTE.match(item.element_id):
        return f'{tag}[id="{item.element_id}"]'
    if item.name and _SAFE_ATTRIBUTE.match(item.name):
        return f'{tag}[name="{item.name}"]'
    return None


def resolve_target(page: Page, item: DiscoveredField) -> ResolvedTarget:
    """Resolve one field. Never raises: any failure becomes a ``problem`` code."""
    selector = selector_for(item)
    if selector is None:
        return ResolvedTarget(field=item, problem="no_stable_locator")
    expected = len(item.options) if item.control_type in {"radio_group", "checkbox_group"} else 1
    try:
        locator = page.locator(selector)
        count = locator.count()
        if count == 0:
            return ResolvedTarget(field=item, problem="locator_missing")
        if count != expected:
            return ResolvedTarget(field=item, problem="locator_not_unique")
        for index in range(count):
            member = locator.nth(index)
            if not member.is_visible():
                return ResolvedTarget(field=item, problem="not_visible")
            if not member.is_enabled():
                return ResolvedTarget(field=item, problem="not_enabled")
        target = ResolvedTarget(field=item, locator=locator, members=count)
        target.preexisting = has_existing_value(target)
        return target
    except Exception:
        return ResolvedTarget(field=item, problem="locator_error")


def has_existing_value(target: ResolvedTarget) -> bool:
    """True if the control already holds data (or its state cannot be established). Never exposes it."""
    assert target.locator is not None
    control = target.field.control_type
    try:
        if control in {"radio_group", "checkbox_group"}:
            return any(target.locator.nth(i).is_checked() for i in range(target.members))
        if control == "checkbox":
            return target.locator.is_checked()
        return target.locator.input_value() != ""
    except Exception:
        return True  # fail closed: unknown state is treated as pre-existing data
