"""Find the one native submit control of the application form (read-only).

Deterministic, accessible evidence only: a visible control inside a ``<form>`` that
the browser itself treats as a submit control (``<button>`` without a type or with
``type=submit``, ``<input type=submit|image>``), whose accessible name is one of a
short, exact allow-list. Exactly one such visible control must exist on the whole
page. Zero, several, a disabled one, an unrecognised name, or a control in a
different form than the approved fields all stop the operation and hand control to
the user. No guessing, no fallback selectors. No Playwright call here changes
anything.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Locator, Page

# Native submit controls only. ``button[type=button|reset]`` and anything outside a form are excluded.
_SUBMIT_SELECTOR = ('button:not([type]), button[type="submit" i], input[type="submit" i], input[type="image" i]')
ALLOWED_NAMES = frozenset({"submit application", "submit my application", "submit"})


@dataclass
class SubmitControl:
    locator: Locator
    name: str
    form_index: int
    form_action_host: str | None


@dataclass
class SubmitProblem:
    code: str


def _norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip()).casefold()


def find_submit_control(page: Page) -> SubmitControl | SubmitProblem:
    """Return the single submit control, or a ``SubmitProblem`` with a stable code. Never raises."""
    try:
        forms = page.locator("form")
        form_count = forms.count()
        visible: list[tuple[int, Locator]] = []
        for form_index in range(form_count):
            candidates = forms.nth(form_index).locator(_SUBMIT_SELECTOR)
            for position in range(candidates.count()):
                candidate = candidates.nth(position)
                if candidate.is_visible():
                    visible.append((form_index, candidate))
        if not visible:
            return SubmitProblem("submit_control_missing")
        if len(visible) != 1:
            return SubmitProblem("submit_control_ambiguous")
        form_index, control = visible[0]
        if not control.is_enabled():
            return SubmitProblem("submit_control_not_enabled")
        name = _name_of(control)
        if _norm(name) not in ALLOWED_NAMES:
            return SubmitProblem("submit_control_name_unrecognized")
        return SubmitControl(locator=control, name=" ".join(name.split()), form_index=form_index,
                             form_action_host=_action_host(page, forms.nth(form_index)))
    except Exception:
        return SubmitProblem("submit_control_error")


def _name_of(control: Locator) -> str:
    aria = control.get_attribute("aria-label")
    if aria and aria.strip():
        return aria
    value = control.get_attribute("value")
    kind = (control.get_attribute("type") or "").lower()
    if value and value.strip() and kind in {"submit", "image"}:
        return value
    return control.inner_text()


def _action_host(page: Page, form: Locator) -> str | None:
    """Host the form posts to, when it declares an action. ``None`` means the page itself."""
    action = form.get_attribute("action")
    if not action or not action.strip():
        return None
    return (urlparse(urljoin(page.url, action.strip())).hostname or "").lower() or None


def is_submit_control_visible(page: Page) -> bool:
    """True while any native submit control is visible (used to tell whether the form is still shown)."""
    forms = page.locator("form")
    for form_index in range(forms.count()):
        candidates = forms.nth(form_index).locator(_SUBMIT_SELECTOR)
        for position in range(candidates.count()):
            if candidates.nth(position).is_visible():
                return True
    return False
