"""Positive-evidence check after the single click.

A click that returned is NOT proof of submission. ``find_evidence`` reports success
only when ALL of these hold on the live page:

* the page is still on an allowed Greenhouse host (an unexpected redirect is not success);
* no native submit control is visible any more (the form is gone); and
* a recognised portal confirmation signal is present: a confirmation heading/message
  (``confirmation_text``) or a confirmation-like final URL that differs from the
  pre-click location (``confirmation_url``).

It polls read-only until a deadline and never clicks, retries or navigates.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from urllib.parse import urlparse

from playwright.sync_api import Page

from app.application_submission.submit_locator import is_submit_control_visible

_TEXT_SIGNALS = (
    ("thank_you_for_applying", re.compile(r"thank you for applying", re.I)),
    ("application_submitted", re.compile(r"your application (has been|was) (successfully )?(submitted|received)", re.I)),
    ("application_received", re.compile(r"we(?:'|’)?ve received your application|application received", re.I)),
)
_URL_SIGNAL = re.compile(r"(?:^|[/?#&=_-])(confirmation|confirmed|thank-?you|thanks)(?:$|[/?#&=_-])", re.I)
POLL_INTERVAL_MS = 250


@dataclass(frozen=True)
class Evidence:
    kind: str  # confirmation_text | confirmation_url
    reference: str  # safe: URL without query, plus the signal id


@dataclass(frozen=True)
class Unconfirmed:
    reason: str  # unexpected_redirect | no_confirmation_evidence


def _allowed_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host == "greenhouse.io" or host.endswith(".greenhouse.io")


def _without_query(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def find_evidence(page: Page, *, before_url: str, timeout_s: float) -> Evidence | Unconfirmed:
    """Poll for a positive portal signal. Raises if the page/browser is gone (the caller records unknown)."""
    deadline = time.monotonic() + timeout_s
    last: Unconfirmed = Unconfirmed("no_confirmation_evidence")
    while True:
        url = page.url
        if not _allowed_host(url):
            return Unconfirmed("unexpected_redirect")
        try:
            form_gone = not is_submit_control_visible(page)
            if form_gone:
                if url.split("#")[0] != before_url.split("#")[0] and _URL_SIGNAL.search(url):
                    return Evidence("confirmation_url", _without_query(url))
                body = page.locator("body").inner_text(timeout=2_000)
                for signal, pattern in _TEXT_SIGNALS:
                    if pattern.search(body):
                        return Evidence("confirmation_text", f"{_without_query(url)}#{signal}")
        except Exception:
            if page.is_closed():
                raise
            # A navigation may be mid-flight (execution context destroyed): read again, never re-click.
        if time.monotonic() >= deadline:
            return last
        page.wait_for_timeout(POLL_INTERVAL_MS)
