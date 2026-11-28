"""Perform one approved field operation with a small whitelist of Playwright calls.

Allowed: ``fill`` (text-like), ``select_option`` (native select by index),
``check`` (radio / checkbox only, never uncheck), ``set_input_files`` (the one
approved resume). Nothing here clicks a button, presses a key, submits, runs
page scripts, or navigates. A static test enforces the whitelist.
"""

from __future__ import annotations

from app.application_execution.fill_planner import PlannedOperation
from app.application_execution.locator_resolver import ResolvedTarget


class FillError(Exception):
    """The operation did not complete. The control state is uncertain; it is not retried."""


def execute(operation: PlannedOperation, target: ResolvedTarget) -> None:
    locator = target.locator
    if locator is None:
        raise FillError("no_locator")
    try:
        if operation.action == "fill":
            locator.fill(operation.value)
        elif operation.action == "select":
            assert operation.option_index is not None
            locator.select_option(index=operation.option_index)
        elif operation.action in {"choose", "check"} and operation.option_index is not None:
            locator.nth(operation.option_index).check()
        elif operation.action == "check":
            locator.check()
        elif operation.action == "upload":
            assert operation.resume is not None
            locator.set_input_files(str(operation.resume.path))
        else:
            raise FillError("unknown_action")
    except FillError:
        raise
    except Exception as error:
        raise FillError("fill_error") from error
