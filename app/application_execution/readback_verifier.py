"""Read the live control state back and compare it with the approved expectation.

The result is only ``(ok, reason_code)``. Actual values are never returned,
stored or logged. A read that fails is a mismatch, never a pass.
"""

from __future__ import annotations

import re

from app.application_execution.fill_planner import PlannedOperation
from app.application_execution.locator_resolver import ResolvedTarget


def _lines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _squash(text: str | None) -> str:
    return " ".join((text or "").split())


def verify(operation: PlannedOperation, target: ResolvedTarget) -> tuple[bool, str]:
    locator = target.locator
    if locator is None:
        return False, "readback_mismatch"
    try:
        action = operation.action
        if action == "fill":
            return (_lines(locator.input_value()) == _lines(operation.value), "readback_mismatch")
        if action == "select":
            selected = locator.locator("option:checked")
            ok = selected.count() == 1 and _squash(selected.text_content()) == _squash(operation.value)
            return ok, "readback_mismatch"
        if action in {"choose", "check"} and operation.option_index is not None:
            states = [locator.nth(i).is_checked() for i in range(target.members)]
            if action == "choose":  # a radio group: exactly the approved option is selected
                ok = states[operation.option_index] and sum(states) == 1
            else:  # checkbox group: the approved option is checked (others were not touched)
                ok = states[operation.option_index]
            return ok, "readback_mismatch"
        if action == "check":
            return locator.is_checked(), "readback_mismatch"
        if action == "upload":
            assert operation.resume is not None
            shown = re.split(r"[\\/]", locator.input_value())[-1]
            return shown == operation.resume.filename, "readback_mismatch"
    except Exception:
        return False, "readback_mismatch"
    return False, "readback_mismatch"
