"""The only module that performs the submission action: ONE native click.

Rules (enforced by static tests): this file contains exactly one ``.click(`` call;
no key press, no ``submit()`` / ``requestSubmit`` script, no direct HTTP request,
no retry loop. Any exception from the click is reported to the caller, which must
treat the outcome as uncertain (``submission_unknown``) and never click again.
"""

from __future__ import annotations

from app.application_submission.submit_locator import SubmitControl

CLICK_TIMEOUT_MS = 15_000


def click_once(control: SubmitControl) -> None:
    """Click the located native submit control exactly once. Exceptions propagate (uncertain outcome)."""
    control.locator.click(timeout=CLICK_TIMEOUT_MS)
