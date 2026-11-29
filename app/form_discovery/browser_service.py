"""One temporary headed browser, manual navigation, explicit current-page scans."""

import threading
from datetime import UTC, datetime
from collections.abc import Callable
from pathlib import Path
from playwright.sync_api import Page

from app.application_execution.browser_worker import BrowserWorker
from app.browser.browser_session import BrowserLaunchError, BrowserNavigationError, BrowserSession
from app.form_discovery.current_page import CurrentPageReport, inspect_current_page, safe_url, provider_for_url
from app.application_tracking.workday import WorkdayEvent
from app.application_tracking.repository import WorkdayTracking
from app.form_discovery.dom_scan import PRE_SCAN_WAIT_MS
from app.form_discovery.service import DiscoveryInProgressError
from app.mapping_review.digest import sha256_hex
from app.mapping_review.service import MappingReviewService, ReviewError
from app.mapping_review.models import ReviewView
from app.application_execution.approval_gate import VerifiedApproval
from app.form_discovery.workday_fill import WorkdayFillResult, fill_text_fields
from app.application_execution.resume_resolver import ResumeProblem, resolve_resume
from app.candidate_profile.service import ProfileService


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
    def __init__(self, session_factory: Callable[[], BrowserSession] = lambda: BrowserSession(headless=False),
                 *, profile_path: Path | None = None, base_dir: Path | None = None,
                 tracking: WorkdayTracking | None = None) -> None:
        self._base_dir = base_dir or Path(__file__).resolve().parents[2]
        self._profile_path = profile_path or self._base_dir / "candidate_data" / "profile.yaml"
        self._factory = session_factory
        self._worker: BrowserWorker | None = None
        self._page: Page | None = None
        self._opened_url = ""
        self._lock = threading.Lock()
        self._revision = 0
        self._review_context: tuple[str, str, int] | None = None
        self._consumed_review: str | None = None
        self._upload_preview = None
        self._tracking = tracking
        self.run_id: str | None = None
        self.tracking_error: str | None = None
        self._review_page: str | None = None
        self._tracked_review: str | None = None

    def _track(self, state: str, *, review_id: str | None = None,
               page_key: str | None = None, verified_count: int = 0, manual_count: int = 0) -> None:
        if self._tracking is None or self.run_id is None:
            return
        try:
            self._tracking.append(self.run_id, WorkdayEvent(
                state=state, review_id=review_id, page_key=page_key,
                verified_count=verified_count, manual_count=manual_count))
        except Exception:
            self.tracking_error = "Workday history could not be updated. This run's history may be incomplete."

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
            self.run_id = None
            if self._tracking is not None and provider_for_url(url) == "workday":
                try:
                    self.run_id = self._tracking.start(url)
                except Exception:
                    self.tracking_error = "Workday tracking could not start. This browser session is not recorded."
        finally:
            self._lock.release()

    def scan(self) -> CurrentPageReport:
        self._acquire()
        try:
            self._revision += 1
            return self._inspect(record=True)
        finally:
            self._lock.release()

    def _inspect(self, wait_ms: int = PRE_SCAN_WAIT_MS, *, record: bool = False) -> CurrentPageReport:
        if self._worker is None:
            raise DiscoveryBrowserError("Open a discovery browser first.")
        try:
            result = self._worker.call(lambda _: inspect_current_page(self._page, self._opened_url, wait_ms))
            status = result.report.discovery_status
            if record:
                self._track("inspection_blocked" if status == "blocked" else
                            "inspection_failed" if status == "failed" else "inspection_ready",
                            page_key=result.page_key)
            return result
        except Exception:
            self._close("session_lost")
            raise DiscoveryBrowserError("The page could not be inspected. The session was released; open a fresh browser to continue.") from None

    def start_review(self, reviews: MappingReviewService) -> ReviewView:
        """Scan the current Workday page; reuse the one shared review service."""
        self._acquire()
        try:
            self._revision += 1
            self._upload_preview = None
            revision = self._revision
            result = self._inspect(record=True)
            if (result.provider != "workday" or result.report.discovery_status in {"blocked", "failed"}
                    or result.page_key not in {"applyFlowMyInfoPage", "applyFlowPrimaryQuestionsPage",
                                               "applyFlowVoluntaryDisclosuresPage", "applyFlowMyExpPage"}):
                raise DiscoveryBrowserError(
                    "Review requires a captured Workday application step with usable discovery. "
                    "Review summaries and unknown steps remain manual.")
            binding = page_binding(result)
            self._review_context = (result.report.discovery_id, binding, revision)
            self._review_page = result.page_key
        finally:
            self._lock.release()
        # Do not hold the browser lock while entering the review service: review
        # requests acquire the locks in the opposite direction during revalidation.
        view = reviews.start(result.report, page_binding=binding,
                             freshness_check=lambda: self._review_is_current(revision, binding),
                             page_label={"applyFlowMyInfoPage": "Workday: My Information",
                                         "applyFlowPrimaryQuestionsPage": "Workday: Application Questions",
                                         "applyFlowVoluntaryDisclosuresPage": "Workday: Voluntary Disclosures",
                                         "applyFlowMyExpPage": "Workday: Resume attachment only"}[result.page_key])
        self._acquire()
        try:
            if self._revision == revision:
                self._tracked_review = view.review_id
                self._track("review_ready", review_id=view.review_id, page_key=result.page_key)
        finally:
            self._lock.release()
        return view

    def preview_resume(self, reviews: MappingReviewService, review_id: str) -> dict[str, str]:
        """Show the exact approved filename before its separate upload confirmation."""
        def preview(artifact, report):
            self._acquire()
            try:
                context = self._review_context
                if (context is None or context[0] != artifact.discovery_id or context[2] != self._revision
                        or self._consumed_review == review_id):
                    raise DiscoveryBrowserError("Start a fresh page review before previewing an upload.")
                files = [(entry, field) for entry in artifact.approved_fields for field in report.fields
                         if entry.field_id == field.field_id and field.html_type == "workday-resume"]
                if len(files) != 1:
                    raise DiscoveryBrowserError("Exactly one approved resume attachment is required.")
                entry, field = files[0]
                try:
                    resume = resolve_resume(entry=entry, field=field,
                        profile_loader=lambda: ProfileService().load(self._profile_path),
                        expected_profile_fingerprint=artifact.profile_fingerprint, base_dir=self._base_dir)
                except ResumeProblem as error:
                    raise DiscoveryBrowserError(f"Resume cannot be previewed ({error.code}).") from None
                self._upload_preview = (review_id, resume)
                return {"review_id": review_id, "filename": resume.filename, "destination": field.label or "Resume"}
            finally:
                self._lock.release()
        return reviews.use_approval(review_id, preview)

    def fill_review(self, reviews: MappingReviewService, review_id: str,
                    confirm_upload: bool = False) -> WorkdayFillResult:
        """Consume one signed, page-bound review after the user's explicit fill request."""
        attempt_started = False
        def consume(artifact, report):
            nonlocal attempt_started
            self._acquire()
            try:
                context = self._review_context
                if (context is None or context[0] != artifact.discovery_id or context[2] != self._revision
                        or self._worker is None or self._consumed_review == review_id
                        or not artifact.approved_fields):
                    raise DiscoveryBrowserError("This review cannot fill the current page. Start a new page review.")
                self._consumed_review = review_id
                verified = VerifiedApproval(artifact=artifact, report=report, application_url=report.requested_url)
                resumes = {}
                for entry in verified.entries():
                    field = verified.approved_field(entry.field_id)
                    if field.html_type != "workday-resume":
                        continue
                    if not confirm_upload:
                        resumes[entry.field_id] = ResumeProblem("upload_not_confirmed")
                        continue
                    try:
                        resumes[entry.field_id] = resolve_resume(
                            entry=entry, field=field, profile_loader=lambda: ProfileService().load(self._profile_path),
                            expected_profile_fingerprint=artifact.profile_fingerprint, base_dir=self._base_dir)
                        preview = self._upload_preview
                        if (preview is None or preview[0] != review_id
                                or preview[1] != resumes[entry.field_id]):
                            resumes[entry.field_id] = ResumeProblem("resume_preview_required")
                    except ResumeProblem as error:
                        resumes[entry.field_id] = error
                worker = self._worker
                attempt_started = True
                self._track("fill_started", review_id=review_id, page_key=self._review_page)
                try:
                    result = worker.call(lambda _: fill_text_fields(
                        self._page, verified,
                        lambda: inspect_current_page(self._page, self._opened_url, 0),
                        context[1], page_binding,
                        lambda: self._revision == context[2] and datetime.now(UTC) < artifact.expires_at,
                        resumes))
                    self._track("fill_verified" if result.status == "verified" else "fill_stopped",
                                review_id=review_id, page_key=self._review_page,
                                verified_count=sum(row.status == "filled_verified" for row in result.fields),
                                manual_count=result.manual_count)
                    return result
                except Exception:
                    # Stop an overrunning worker before a potentially slow history write.
                    self._revision += 1
                    self._track("fill_uncertain", review_id=review_id, page_key=self._review_page)
                    raise DiscoveryBrowserError(
                        "Filling stopped with an uncertain result. Inspect the browser; do not retry this review.") from None
                finally:
                    # Includes timeouts: the worker checks this before every subsequent write.
                    self._revision += 1
            finally:
                self._lock.release()
        try:
            return reviews.use_approval(review_id, consume)
        except (ReviewError, DiscoveryBrowserError):
            if self._lock.acquire(blocking=False):
                try:
                    if not attempt_started and review_id == self._tracked_review:
                        self._track("fill_refused", review_id=review_id, page_key=self._review_page)
                finally:
                    self._lock.release()
            raise

    def _review_is_current(self, revision: int, binding: str) -> bool:
        self._acquire()
        try:
            return (revision == self._revision and self._worker is not None
                    and page_binding(self._inspect(wait_ms=0)) == binding)
        finally:
            self._lock.release()

    def _close(self, reason: str = "closed") -> None:
        self._track(reason)
        self.run_id = None
        self._revision += 1
        self._review_context = None
        self._tracked_review = None
        self._review_page = None
        self._upload_preview = None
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
