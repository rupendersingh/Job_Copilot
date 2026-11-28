"""One temporary headed browser, manual navigation, explicit current-page scans."""

import threading
from datetime import UTC, datetime
from collections.abc import Callable
from playwright.sync_api import Page

from app.application_execution.browser_worker import BrowserWorker
from app.browser.browser_session import BrowserLaunchError, BrowserNavigationError, BrowserSession
from app.form_discovery.current_page import CurrentPageReport, inspect_current_page, safe_url
from app.form_discovery.dom_scan import PRE_SCAN_WAIT_MS
from app.form_discovery.service import DiscoveryInProgressError
from app.mapping_review.digest import sha256_hex
from app.mapping_review.service import MappingReviewService
from app.mapping_review.models import ReviewView
from app.application_execution.approval_gate import VerifiedApproval
from app.form_discovery.workday_fill import WorkdayFillResult, fill_text_fields


def page_binding(result: CurrentPageReport) -> str:
    """Bind the page marker, safe URL, gates and structure, excluding scan ids/times."""
    report = result.report
    return sha256_hex({
        "provider": result.provider, "page": result.page_key,
        "requested_url": report.requested_url, "final_url": report.final_url,
        "status": report.discovery_status,
        "issues": [issue.model_dump(mode="json") for issue in report.issues],
        "fields": [field.model_dump(mode="json", exclude={"field_id"}) for field in report.fields],
    })


class DiscoveryBrowserError(RuntimeError):
    """Safe, non-sensitive error suitable for the local UI."""


def _launch_failure_message(error: Exception) -> str:
    """Return fixed diagnostics; never echo a URL, page text or browser traceback."""
    if isinstance(error, BrowserLaunchError):
        return "Chromium could not start. Check that Playwright Chromium is installed."
    if isinstance(error, BrowserNavigationError):
        cause = error.__cause__
        if cause is not None and "ERR_NETWORK_ACCESS_DENIED" in str(cause):
            return ("Chromium started, but network access to the posting was denied "
                    "(ERR_NETWORK_ACCESS_DENIED). Restart the local app in an environment "
                    "with network permission, then open the posting again.")
        return "Chromium started, but the posting could not be loaded. Check the URL and network connection."
    return "Could not open the discovery browser. Check browser installation and network access."


class DiscoveryBrowserService:
    def __init__(self, session_factory: Callable[[], BrowserSession] = lambda: BrowserSession(headless=False)) -> None:
        self._factory = session_factory
        self._worker: BrowserWorker | None = None
        self._page: Page | None = None
        self._opened_url = ""
        self._lock = threading.Lock()
        self._revision = 0
        self._review_context: tuple[str, str, int] | None = None
        self._consumed_review: str | None = None

    def _acquire(self) -> None:
        if not self._lock.acquire(blocking=False):
            raise DiscoveryInProgressError("The discovery browser is busy. Wait for the current operation.")

    def launch(self, url: str) -> None:
        self._acquire()
        try:
            if self._worker is not None:
                raise DiscoveryBrowserError("Close the existing discovery browser before opening another.")
            worker = BrowserWorker(self._factory)
            try:
                worker.start()
                self._page = worker.call(lambda session: session.open_interactive_page(url))
            except Exception as error:
                worker.close()
                self._page = None
                raise DiscoveryBrowserError(_launch_failure_message(error)) from None
            self._opened_url = safe_url(url)
            self._worker = worker
        finally:
            self._lock.release()

    def scan(self) -> CurrentPageReport:
        self._acquire()
        try:
            self._revision += 1
            return self._inspect()
        finally:
            self._lock.release()

    def _inspect(self, wait_ms: int = PRE_SCAN_WAIT_MS) -> CurrentPageReport:
        if self._worker is None:
            raise DiscoveryBrowserError("Open a discovery browser first.")
        try:
            return self._worker.call(lambda _: inspect_current_page(self._page, self._opened_url, wait_ms))
        except Exception:
            self._close()
            raise DiscoveryBrowserError("The page could not be inspected. The session was released; open a fresh browser to continue.") from None

    def start_review(self, reviews: MappingReviewService) -> ReviewView:
        """Scan the current Workday page; reuse the one shared review service."""
        self._acquire()
        try:
            self._revision += 1
            revision = self._revision
            result = self._inspect()
            if (result.provider != "workday" or result.report.discovery_status in {"blocked", "failed"}
                    or result.page_key not in {"applyFlowMyInfoPage", "applyFlowPrimaryQuestionsPage",
                                               "applyFlowVoluntaryDisclosuresPage"}):
                raise DiscoveryBrowserError(
                    "Review requires a captured Workday application step with usable discovery. "
                    "My Experience, Review summaries and unknown steps remain manual.")
            binding = page_binding(result)
            self._review_context = (result.report.discovery_id, binding, revision)
        finally:
            self._lock.release()
        # Do not hold the browser lock while entering the review service: review
        # requests acquire the locks in the opposite direction during revalidation.
        return reviews.start(result.report, page_binding=binding,
                             freshness_check=lambda: self._review_is_current(revision, binding),
                             page_label={"applyFlowMyInfoPage": "Workday: My Information",
                                         "applyFlowPrimaryQuestionsPage": "Workday: Application Questions",
                                         "applyFlowVoluntaryDisclosuresPage": "Workday: Voluntary Disclosures"}[result.page_key])

    def fill_review(self, reviews: MappingReviewService, review_id: str) -> WorkdayFillResult:
        """Consume one signed, page-bound review after the user's explicit fill request."""
        def consume(artifact, report):
            self._acquire()
            try:
                context = self._review_context
                if (context is None or context[0] != artifact.discovery_id or context[2] != self._revision
                        or self._worker is None or self._consumed_review == review_id
                        or not artifact.approved_fields):
                    raise DiscoveryBrowserError("This review cannot fill the current page. Start a new page review.")
                self._consumed_review = review_id
                verified = VerifiedApproval(artifact=artifact, report=report, application_url=report.requested_url)
                worker = self._worker
                try:
                    return worker.call(lambda _: fill_text_fields(
                        self._page, verified,
                        lambda: inspect_current_page(self._page, self._opened_url, 0),
                        context[1], page_binding,
                        lambda: self._revision == context[2] and datetime.now(UTC) < artifact.expires_at))
                except Exception:
                    raise DiscoveryBrowserError(
                        "Filling stopped with an uncertain result. Inspect the browser; do not retry this review.") from None
                finally:
                    # Includes timeouts: the worker checks this before every subsequent write.
                    self._revision += 1
            finally:
                self._lock.release()
        return reviews.use_approval(review_id, consume)

    def _review_is_current(self, revision: int, binding: str) -> bool:
        self._acquire()
        try:
            return (revision == self._revision and self._worker is not None
                    and page_binding(self._inspect(wait_ms=0)) == binding)
        finally:
            self._lock.release()

    def _close(self) -> None:
        self._revision += 1
        self._review_context = None
        if self._worker is not None:
            self._worker.close()
        self._worker = None
        self._page = None
        self._opened_url = ""

    def close(self) -> None:
        self._acquire()
        try:
            self._close()
        finally:
            self._lock.release()
