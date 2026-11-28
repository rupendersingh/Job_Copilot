"""Orchestrate one transient, read-only form discovery at a time."""

from __future__ import annotations

from collections.abc import Callable
import threading

from playwright.sync_api import Page

from app.browser.browser_session import BrowserNavigationError, BrowserSession, BrowserSessionError
from app.form_discovery.builder import build_report, failed_report, new_discovery_id
from app.form_discovery.dom_scan import scan_page
from app.form_discovery.models import DiscoveryReport, RawPageScan


class DiscoveryInProgressError(RuntimeError):
    """Raised when a discovery is requested while another one is running."""


def _describe(error: BaseException) -> str:
    cause = error.__cause__
    detail = str(cause).strip().splitlines()[0] if cause is not None and str(cause).strip() else ""
    return f"{error} ({type(cause).__name__}: {detail})" if detail else str(error)


class FormDiscoveryService:
    """Run discovery in a temporary browser session and return the report.

    The service keeps no reference to any report, page content or browser
    state after ``discover`` returns.
    """

    def __init__(
        self,
        session_factory: Callable[[], BrowserSession] = BrowserSession,
        scanner: Callable[[Page], RawPageScan] = scan_page,
    ) -> None:
        self._session_factory = session_factory
        self._scanner = scanner
        self._lock = threading.Lock()

    def discover(self, url: str) -> DiscoveryReport:
        if not self._lock.acquire(blocking=False):
            raise DiscoveryInProgressError("A form discovery is already running; only one runs at a time.")
        try:
            discovery_id = new_discovery_id()
            try:
                with self._session_factory() as session:
                    scan = session.inspect_page(url, self._scanner)
            except BrowserNavigationError as error:
                return failed_report(discovery_id=discovery_id, requested_url=url,
                                     code="navigation_failed", message=_describe(error))
            except BrowserSessionError as error:
                return failed_report(discovery_id=discovery_id, requested_url=url,
                                     code="browser_error", message=_describe(error))
            except Exception as error:  # inspection or scan-contract failure
                return failed_report(discovery_id=discovery_id, requested_url=url, code="inspection_failed",
                                     message=f"Page inspection failed ({type(error).__name__}).")
            return build_report(scan, discovery_id=discovery_id, requested_url=url)
        finally:
            self._lock.release()
