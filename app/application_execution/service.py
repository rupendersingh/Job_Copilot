"""Controlled, human-supervised filling of approved Greenhouse fields (Milestone 8).

One operation at a time. The lifecycle is an explicit state machine
(``models.TRANSITIONS``)::

    approval_check -> page_verification -> preview_pending
        -> awaiting_execution_confirmation -> filling -> verification
        -> completed | partial        (blocked | failed | cancelled from most states)

Trust model
-----------
* The only input is a Milestone 7 ``ApprovalArtifact``. It is verified through the
  review service (signature, review, expiry, profile and rules freshness) at start,
  on every view before filling, and again on confirmation. A client flag is never
  trusted.
* The approved discovery was client-supplied and unsigned, so the approval proves
  what the user reviewed, not that the page is genuine. Before anything is filled
  the exact reviewed URL is reopened, the final location and page identity are
  checked, a fresh read-only discovery is taken, and the relevant structure is
  compared with the approved snapshot by canonical fingerprint. Any material
  difference aborts the whole operation.
* Nothing is stored: no SQLite, files, screenshots or logs. Views contain no
  candidate values. The browser is released on cancel, block, shutdown or
  supersede; after a completed fill it is left open for the user, who submits
  manually. This package never clicks submit, presses a key or submits a form.
  Milestone 9 (``app/application_submission``) adds a separate, explicitly confirmed
  submission step; the only integration is the in-memory ``ExecutionHandoff`` below.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from playwright.sync_api import Page

from app.application_execution import fill_executor, readback_verifier
from app.application_execution.approval_gate import (
    ApprovalGateError,
    ApprovalProvider,
    VerifiedApproval,
    check_application_url,
    verify_approval,
)
from app.application_execution.browser_worker import BrowserWorker, WorkerClosedError
from app.application_execution.fill_planner import PlannedOperation, PlanResult, plan_operations
from app.application_execution.locator_resolver import ResolvedTarget, has_existing_value, resolve_target
from app.application_execution.models import (
    TERMINAL_STATES,
    TRANSITIONS,
    ConfirmRequest,
    ExecutionPreview,
    ExecutionState,
    ExecutionSummary,
    ExecutionView,
    FieldResult,
    PlannedField,
    SkippedField,
    UploadPlan,
)
from app.application_execution.page_verifier import (
    compare_structure,
    identity_mismatch,
    job_identity,
    page_fingerprint,
)
from app.application_execution.resume_resolver import ResumeFile, ResumeProblem, resolve_resume, still_unchanged
from app.browser.browser_session import BrowserSession
from app.candidate_profile.models import CandidateProfile
from app.form_discovery.builder import build_report, new_discovery_id
from app.form_discovery.dom_scan import scan_page
from app.form_discovery.models import DiscoveryReport, RawPageScan

MAX_REMEMBERED = 5
_BUSY_STATES = frozenset({"approval_check", "page_verification", "filling", "verification"})
_PRE_FILL_STATES = frozenset({"preview_pending", "awaiting_execution_confirmation"})
_NOT_APPROVED_STATUS = {
    "rejected_by_user": ("skipped", "rejected_by_user"),
    "manual_chosen_by_user": ("manual_required", "manual_chosen_by_user"),
    "manual_required": ("manual_required", "manual_required"),
    "unmapped": ("manual_required", "unmapped"),
    "unsupported": ("unsupported", "unsupported_control"),
    "restricted": ("restricted", "restricted_field"),
}


class ExecutionError(Exception):
    """Base class for execution failures (the API layer maps these to HTTP codes)."""


class ExecutionNotFoundError(ExecutionError):
    """No such execution (404)."""


class ExecutionBusyError(ExecutionError):
    """Another operation is running; only one fills at a time (409)."""


class ExecutionStateError(ExecutionError):
    """The request is not allowed in the current state, including a duplicate request (409)."""


class ConfirmationRequiredError(ExecutionError):
    """The explicit confirmation was not given (409)."""


# --------------------------------------------------------------------------
# In-memory operation
# --------------------------------------------------------------------------


@dataclass
class ExecutionHandoff:
    """What a *completed* fill leaves in memory for the Milestone 9 submission step.

    Holds the verified approval, the operations that were filled and verified (they carry the
    approved values so the submission step can re-read them) and the live page. It is dropped on
    release, cancel, supersede, trim, shutdown and after the submission step concludes. It is never
    serialized or logged.
    """

    verified: VerifiedApproval
    operations: list[PlannedOperation]
    results: list[FieldResult]
    page: Page
    fingerprint: str
    page_title: str | None
    application_url: str


class _Operation:
    def __init__(self, verified: VerifiedApproval, now: datetime) -> None:
        self.id = f"execution_{uuid4().hex}"
        self.review_id = verified.artifact.review_id
        self.discovery_id = verified.artifact.discovery_id
        self.created_at = self.updated_at = now
        self.state: ExecutionState = "approval_check"
        self.history: list[str] = ["approval_check"]
        self.message = "Approval verified; opening the reviewed page."
        self.blocked_reasons: list[str] = []
        self.verified: VerifiedApproval | None = verified
        self.eligible = len(verified.artifact.approved_fields)
        self.not_approved = list(verified.artifact.not_approved_fields)
        self.worker: BrowserWorker | None = None
        self.cancel = threading.Event()
        self.page: Page | None = None
        self.fingerprint: str | None = None
        self.page_title: str | None = None
        self.targets: dict[str, ResolvedTarget] = {}
        self.resumes: dict[str, ResumeFile | ResumeProblem] = {}
        self.plan: PlanResult | None = None
        self.preview: ExecutionPreview | None = None
        self.results: list[FieldResult] = []
        self.handoff: ExecutionHandoff | None = None
        self.run_id: str | None = None  # Milestone 10 tracking record, when a tracker is configured
        # Milestone 11: the live page handle, kept (it holds no candidate values) so a window the user
        # closed can be detected for as long as the worker is open. Released with the worker.
        self.live_page: Page | None = None

    def wipe(self) -> None:
        """Drop everything that holds candidate values or browser handles."""
        self.verified = None
        self.plan = None
        self.targets = {}
        self.resumes = {}
        self.page = None


class _Outcome:
    def __init__(self, kind: str, reasons: list[str] | None = None, message: str = "") -> None:
        self.kind = kind  # ready | blocked | failed | cancelled
        self.reasons = reasons or []
        self.message = message


def _skipped(item: SkippedField) -> FieldResult:
    return FieldResult(field_id=item.field_id, label=item.label, control_type=item.control_type,
                       status=item.status, reason=item.reason)


# --------------------------------------------------------------------------
# Service
# --------------------------------------------------------------------------


class ApplicationExecutionService:
    def __init__(
        self,
        get_provider: Callable[[], ApprovalProvider],
        profile_loader: Callable[[], CandidateProfile],
        *,
        session_factory: Callable[[], BrowserSession] = BrowserSession,
        scanner: Callable[[Page], RawPageScan] = scan_page,
        base_dir: Path | None = None,
        clock: Callable[[], datetime] | None = None,
        tracker: Callable[[], object | None] | None = None,
    ) -> None:
        self._get_provider = get_provider
        # Milestone 10 hook: ``tracker()`` returns the tracking service, which is told when a run starts and
        # when its state changes. Notification only; a tracking failure never changes what happens in the
        # browser (see ``_track``).
        self._tracker = tracker
        self._profile_loader = profile_loader
        self._session_factory = session_factory
        self._scanner = scanner
        self._base_dir = (base_dir or Path.cwd()).resolve()
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.RLock()
        self._ops: dict[str, _Operation] = {}
        self._active: _Operation | None = None
        # Milestone 9 hook: ``probe(execution_id)`` is true while a submission is in flight for that
        # execution; the browser must not be released or superseded then.
        self._submission_busy: Callable[[str], bool] = lambda _execution_id: False

    def set_submission_busy_probe(self, probe: Callable[[str], bool]) -> None:
        self._submission_busy = probe

    # ------------------------------------------------------------------ API

    def start(self, raw_artifact: object) -> ExecutionView:
        """Verify the approval, reopen and verify the live page, and build the preview.

        Raises ``ApprovalGateError`` (no operation is created) if the approval is unusable.
        Page-level outcomes (gates, mismatch, failure) are returned as a terminal view.
        """
        verified = verify_approval(self._get_provider(), raw_artifact)
        with self._lock:
            active = self._active
            if active is not None and (active.state in _BUSY_STATES or self._submission_busy(active.id)):
                raise ExecutionBusyError("Another application operation is running; only one runs at a time.")
            if active is not None:
                self._supersede(active)
            op = _Operation(verified, self._now())
            self._ops[op.id] = op
            self._active = op
            self._trim()
            op.run_id = self._track(lambda t: t.execution_started(
                execution_id=op.id, review_id=op.review_id, discovery_id=op.discovery_id,
                application_url=verified.application_url, page_title=verified.report.page_title, at=op.created_at))
            self._transition(op, "page_verification", "Reopening the reviewed page and verifying it.")

        worker = BrowserWorker(self._session_factory)
        op.worker = worker
        overran = False
        try:
            worker.start()
            outcome = worker.call(lambda session: self._open_and_verify(op, session), timeout=120.0)
        except Exception as error:  # launch, navigation, scan or timeout: the state is uncertain
            overran = True
            op.cancel.set()  # a step that overran its time must not keep working unobserved
            outcome = _Outcome("failed", ["browser_error"], f"The browser step failed ({type(error).__name__}).")
        with self._lock:
            if op.cancel.is_set() and outcome.kind != "ready" and not overran:
                outcome = _Outcome("cancelled", [], "The operation was cancelled.")
            if outcome.kind == "ready" and not op.cancel.is_set():
                self._transition(op, "preview_pending", "The page matches the reviewed form.")
                self._transition(op, "awaiting_execution_confirmation",
                                 "Review the preview and confirm to fill. Nothing has been changed on the page yet.")
            elif outcome.kind == "ready":
                self._finish(op, "cancelled", "The operation was cancelled.", [])
            else:
                self._finish(op, outcome.kind, outcome.message, outcome.reasons)  # type: ignore[arg-type]
                if overran:  # ``_finish`` waited for the worker; a preview the late step built is not valid
                    op.preview = None
            return self._view(op)

    def view(self, execution_id: str) -> ExecutionView:
        with self._lock:
            op = self._get(execution_id)
            if op.state in _PRE_FILL_STATES and self._revalidate_approval(op):
                self._require_browser(op)
            return self._view(op)

    def confirm(self, execution_id: str, request: ConfirmRequest) -> ExecutionView:
        """Fill the approved fields after explicit confirmation, then verify them by read-back."""
        with self._lock:
            op = self._get(execution_id)
            if op.state != "awaiting_execution_confirmation":
                raise ExecutionStateError(f"Filling cannot start from state '{op.state}'.")
            if not request.confirm_fill:
                raise ConfirmationRequiredError("Explicit confirmation is required before any field is changed.")
            if not self._revalidate_approval(op) or not self._require_browser(op):
                return self._view(op)
            assert op.worker is not None
            self._transition(op, "filling", "Filling approved fields. JobCopilot will not submit the application.")
            worker = op.worker

        try:
            outcome = worker.call(lambda session: self._fill(op, request), timeout=300.0)
        except Exception as error:
            op.cancel.set()  # stop a fill that overran its time at the next field; nothing is retried
            outcome = _Outcome("failed", ["browser_error"], f"The browser step failed ({type(error).__name__}).")
            self._mark_unattempted(op, "stopped_after_failure")
        with self._lock:
            self._conclude_fill(op, outcome)
            return self._view(op)

    def cancel(self, execution_id: str) -> ExecutionView:
        """Stop safely. Before filling it cancels; mid-fill it stops after the current field; afterwards it
        only releases the browser."""
        with self._lock:
            op = self._get(execution_id)
            if op.state in _BUSY_STATES:
                op.cancel.set()
                op.message = "Cancellation requested; the operation stops after the current step."
                return self._view(op)
            if op.state not in TERMINAL_STATES:
                self._finish(op, "cancelled", "The operation was cancelled before anything was filled.", [])
            elif op.worker is not None:
                if self._submission_busy(op.id):
                    raise ExecutionBusyError("A submission is in progress for this execution; it cannot be released now.")
                op.handoff = None
                op.worker.close()
                op.message = "The browser was released. Any filled values remain in the page you may have open."
            return self._view(op)

    def shutdown(self) -> None:
        """Release every browser (application shutdown)."""
        with self._lock:
            ops = list(self._ops.values())
        for op in ops:
            op.cancel.set()
        for op in ops:
            op.handoff = None
            if op.worker is not None:
                op.worker.close()

    # -------------------------------------------------- Milestone 9 integration

    def handoff(self, execution_id: str) -> tuple[ExecutionHandoff, BrowserWorker]:
        """Return the handoff of a *completed* execution whose browser is still open, with its worker.

        Raises ``ExecutionNotFoundError`` / ``ExecutionStateError`` otherwise. Read-only: no state change.
        """
        with self._lock:
            op = self._get(execution_id)
            if op.state != "completed":
                raise ExecutionStateError(f"Submission needs a completed fill; this execution is '{op.state}'.")
            if op.handoff is None or op.worker is None or not self._page_alive(op):
                raise ExecutionStateError("The filled page is no longer open. Run a new execution.")
            return op.handoff, op.worker

    def browser_open(self, execution_id: str) -> bool:
        """True while this execution's browser window is open in this process (the live page answers)."""
        op = self._ops.get(execution_id)
        return op is not None and self._page_alive(op)

    def release_handoff(self, execution_id: str, *, close_browser: bool) -> None:
        """Drop the in-memory handoff (candidate values) and optionally release the browser."""
        with self._lock:
            op = self._ops.get(execution_id)
            if op is None:
                return
            op.handoff = None
            if close_browser and op.worker is not None:
                op.worker.close()

    # ------------------------------------------------------------ internals

    def _now(self) -> datetime:
        return self._clock().astimezone(UTC).replace(microsecond=0)

    def _get(self, execution_id: str) -> _Operation:
        op = self._ops.get(execution_id)
        if op is None:
            raise ExecutionNotFoundError("Execution not found. It may have been replaced or lost in a restart.")
        return op

    def _trim(self) -> None:
        dead = [o for o in self._ops.values() if o.state in TERMINAL_STATES and o is not self._active]
        for old in sorted(dead, key=lambda o: o.created_at)[: max(0, len(dead) - MAX_REMEMBERED)]:
            old.handoff = None
            if old.worker is not None:
                old.worker.close()
            del self._ops[old.id]

    def _transition(self, op: _Operation, state: ExecutionState, message: str,
                    reasons: list[str] | None = None) -> None:
        with self._lock:
            if state not in TRANSITIONS[op.state]:
                raise RuntimeError(f"Illegal execution transition {op.state} -> {state}.")
            op.state = state
            op.history.append(state)
            op.message = message
            op.updated_at = self._now()
            self._track(lambda t: t.execution_state(op.id, state, list(reasons or []), op.updated_at))

    def _track(self, call: Callable[[object], object]) -> object | None:
        """Notify the Milestone 10 tracker, if any. Tracking never alters the fill: the tracker records its
        own failures and the history screen shows them; this guard only keeps an unexpected error out."""
        tracker = self._tracker() if self._tracker is not None else None
        if tracker is None:
            return None
        try:
            return call(tracker)
        except Exception:  # noqa: BLE001 - an audit-trail failure must not change the browser workflow
            return None

    def _finish(self, op: _Operation, state: ExecutionState, message: str, reasons: list[str],
                *, release: bool = True) -> None:
        """Enter a terminal state, drop candidate values, and (normally) release the browser."""
        with self._lock:
            self._transition(op, state, message, reasons)
            op.blocked_reasons = list(reasons)
            op.wipe()
            if release and op.worker is not None:
                op.worker.close()

    def _supersede(self, op: _Operation) -> None:
        op.handoff = None
        if op.state not in TERMINAL_STATES:
            self._finish(op, "cancelled", "Superseded by a new operation.", ["superseded"])
        elif op.worker is not None:
            op.worker.close()

    def _page_alive(self, op: _Operation) -> bool:
        """Whether the operation's browser is still usable (Milestone 11).

        The worker thread being alive is not enough: the user can close the headed window at any time.
        While the worker is idle the live page is asked to answer a read-only call; while it is busy the
        browser is in use by this process and counts as open. A page that no longer answers releases the
        worker, so no later step can mistake a dead browser for an open one.
        """
        worker = op.worker
        if worker is None or not worker.is_open:
            return False
        page = op.live_page
        if page is None:
            return True
        try:
            answered = worker.probe(lambda _session: _page_answers(page))
        except WorkerClosedError:
            return False
        except Exception:  # noqa: BLE001 - slow or busy, never a reason to close a browser on a guess
            return True
        if answered is None:
            return True  # busy: a browser step of this process is running
        if not answered:
            op.handoff = None
            worker.close()
        return bool(answered)

    def _require_browser(self, op: _Operation) -> bool:
        """Before filling: the window must still be open, otherwise the operation fails closed."""
        if self._page_alive(op):
            return True
        self._finish(op, "failed", "The browser window was closed before filling started. Nothing was filled; "
                                   "start a new execution.", ["browser_closed"])
        return False

    def _revalidate_approval(self, op: _Operation) -> bool:
        """Re-verify the approval before filling. On failure the operation is blocked and the browser released."""
        assert op.verified is not None
        try:
            fresh = verify_approval(self._get_provider(), op.verified.artifact)
        except ApprovalGateError as error:
            self._finish(op, "blocked", "The approval is no longer valid. Run a new review.", [error.reason])
            return False
        if fresh.artifact.token != op.verified.artifact.token:
            self._finish(op, "blocked", "The approval changed. Run a new review.", ["approval_changed"])
            return False
        return True

    # -- browser-thread work -------------------------------------------------

    def _discover_live(self, page: Page, url: str) -> DiscoveryReport:
        return build_report(self._scanner(page), discovery_id=new_discovery_id(), requested_url=url)

    def _open_and_verify(self, op: _Operation, session: BrowserSession) -> _Outcome:
        verified = op.verified
        assert verified is not None
        page = session.open_interactive_page(verified.application_url)
        op.page = page
        op.live_page = page
        if op.cancel.is_set():
            return _Outcome("cancelled")
        live = self._discover_live(page, verified.application_url)
        problem = self._live_problem(verified, live)
        if problem is not None:
            return problem
        op.fingerprint = page_fingerprint(live)
        op.page_title = live.page_title
        if op.cancel.is_set():  # cancelled, or the caller gave up waiting: do not plan anything
            return _Outcome("cancelled")

        comparison = compare_structure(verified.report, live, [e.field_id for e in verified.entries()])
        if not comparison.ok:
            return _Outcome("blocked", comparison.problems,
                            "The live form no longer matches the form you reviewed. Run a new discovery and review.")
        self._resolve_and_plan(op, verified, comparison.pairs, page, confirm_upload=None)
        if op.cancel.is_set():
            return _Outcome("cancelled")
        return _Outcome("ready")

    def _live_problem(self, verified: VerifiedApproval, live: DiscoveryReport) -> _Outcome | None:
        """Gates, identity and host checks on a fresh live discovery. ``None`` means the page may be used."""
        if live.discovery_status == "blocked":
            codes = [issue.code for issue in live.issues if issue.severity == "blocking"]
            return _Outcome("blocked", codes,
                            "A gate was found on the page (CAPTCHA, login, password, one-time code or redirect). "
                            "Handle it yourself; JobCopilot stops and does not try again.")
        if live.discovery_status == "failed":
            return _Outcome("blocked", [issue.code for issue in live.issues], "The live page could not be inspected reliably.")
        try:
            check_application_url(live.final_url)
        except ApprovalGateError:
            return _Outcome("blocked", ["redirect_host_not_allowed"], "The page is not an allowed Greenhouse page.")
        mismatch = identity_mismatch(verified.report, live)
        if mismatch is not None:
            return _Outcome("blocked", [mismatch],
                            "The live page is not the page that was reviewed. Run a new discovery and review.")
        return None

    def _resolve_and_plan(self, op: _Operation, verified: VerifiedApproval, pairs: dict, page: Page,
                          *, confirm_upload: bool | None, only: set[str] | None = None) -> None:
        """Resolve locators, resolve the resume, and plan. ``confirm_upload=None`` is the preview;
        at fill time an upload happens only if the user confirmed it separately."""
        targets = {field_id: resolve_target(page, live) for field_id, live in pairs.items()}
        resumes: dict[str, ResumeFile | ResumeProblem] = {}
        for entry in verified.entries():
            if entry.control_type != "file" or entry.field_id not in pairs:
                continue
            previous = op.resumes.get(entry.field_id)
            try:
                if isinstance(previous, ResumeFile):
                    if not still_unchanged(previous):
                        raise ResumeProblem("resume_file_changed")
                    resumes[entry.field_id] = previous
                else:
                    resumes[entry.field_id] = resolve_resume(
                        entry=entry, field=pairs[entry.field_id], profile_loader=self._profile_loader,
                        expected_profile_fingerprint=verified.artifact.profile_fingerprint, base_dir=self._base_dir)
            except ResumeProblem as problem:
                resumes[entry.field_id] = problem
        op.targets, op.resumes = targets, resumes
        effective = resumes
        if confirm_upload is False:
            effective = {k: ResumeProblem("upload_not_confirmed") for k in resumes}
        plan = plan_operations(verified, targets, effective)
        if only is not None:  # never act on a field the user did not see in the confirmed preview
            kept = []
            for operation in plan.operations:
                if operation.field_id in only:
                    kept.append(operation)
                else:
                    plan.skipped.append(_skip_like(operation, "changed_since_preview"))
            plan.operations = kept
        op.plan = plan
        if op.preview is None:
            op.preview = self._build_preview(op, verified, plan)

    def _build_preview(self, op: _Operation, verified: VerifiedApproval, plan: PlanResult) -> ExecutionPreview:
        will_fill = [PlannedField(field_id=o.field_id, label=o.label, control_type=o.control_type,  # type: ignore[arg-type]
                                  action=o.action, filename=o.resume.filename if o.resume else None)
                     for o in plan.operations]
        skipped = list(plan.skipped)
        for entry in op.not_approved:
            mapped = _NOT_APPROVED_STATUS.get(entry.reason)
            if mapped is not None:
                skipped.append(SkippedField(field_id=entry.field_id, label=entry.field_label,
                                            control_type=entry.control_type, status=mapped[0], reason=mapped[1]))  # type: ignore[arg-type]
        upload = next((o for o in plan.operations if o.action == "upload" and o.resume), None)
        job_title, company = job_identity(op.page_title)
        return ExecutionPreview(
            job_title=job_title, company=company, page_title=op.page_title,
            application_url=_without_query(verified.application_url), approval_status="valid",
            eligible_fields=op.eligible, will_fill=will_fill,
            skipped=[s for s in skipped if s.status in {"skipped", "unsupported"}],
            manual_fields=[s for s in skipped if s.status == "manual_required"],
            restricted_fields=[s for s in skipped if s.status == "restricted"],
            preexisting_warnings=[s for s in skipped if s.status == "preexisting_value_requires_review"],
            upload=UploadPlan(field_id=upload.field_id, destination_label=upload.label,
                              filename=upload.resume.filename) if upload and upload.resume else None,
            page_fingerprint=op.fingerprint or "",
        )

    def _fill(self, op: _Operation, request: ConfirmRequest) -> _Outcome:
        verified, page, preview = op.verified, op.page, op.preview
        assert verified is not None and page is not None and preview is not None
        # Re-check the page right before changing anything: it may have changed while the preview was open.
        live = self._discover_live(page, verified.application_url)
        problem = self._live_problem(verified, live)
        if problem is not None:
            return problem
        if page_fingerprint(live) != op.fingerprint:
            return _Outcome("blocked", ["page_changed_since_preview"],
                            "The page changed after the preview. Run a new discovery and review.")
        comparison = compare_structure(verified.report, live, [e.field_id for e in verified.entries()])
        if not comparison.ok:
            return _Outcome("blocked", comparison.problems, "The live form no longer matches the reviewed form.")
        self._resolve_and_plan(op, verified, comparison.pairs, page, confirm_upload=request.confirm_upload,
                               only={f.field_id for f in preview.will_fill})
        plan = op.plan
        assert plan is not None
        results = [_skipped(item) for item in plan.skipped]
        results += [_skipped(SkippedField(field_id=e.field_id, label=e.field_label, control_type=e.control_type,
                                          status=_NOT_APPROVED_STATUS[e.reason][0],  # type: ignore[arg-type]
                                          reason=_NOT_APPROVED_STATUS[e.reason][1]))
                    for e in op.not_approved if e.reason in _NOT_APPROVED_STATUS]
        op.results = results

        failed = False
        done: list[PlannedOperation] = []
        operations = plan.operations
        for index, operation in enumerate(operations):
            remaining = operations[index + 1:]
            if op.cancel.is_set():
                self._mark_remaining(op, operations[index:], "cancelled")
                return _Outcome("cancelled", [], "The operation was cancelled.")
            target = op.targets[operation.field_id]
            if page.is_closed() or _location(page.url) != _location(verified.application_url):
                failed = True
                op.results.append(self._result(operation, "failed", "page_changed"))
                self._mark_remaining(op, remaining, "stopped_after_failure")
                break
            if has_existing_value(target):  # a value appeared since planning (for example typed by the user)
                op.results.append(self._result(operation, "preexisting_value_requires_review", "preexisting_value"))
                continue
            try:
                fill_executor.execute(operation, target)
            except fill_executor.FillError:
                failed = True
                op.results.append(self._result(operation, "failed", "fill_error", attempted=True))
                self._mark_remaining(op, remaining, "stopped_after_failure")
                break
            ok, reason = readback_verifier.verify(operation, target)
            if not ok:
                failed = True
                op.results.append(self._result(operation, "verification_mismatch", reason, attempted=True))
                self._mark_remaining(op, remaining, "stopped_after_failure")
                break
            op.results.append(self._result(operation, "filled_verified", "ok", attempted=True))
            done.append(operation)

        if not failed and done:
            self._transition(op, "verification", "Re-reading every filled field to confirm it is stable.")
            for operation in done:  # final pass: late page scripts may have changed a value
                ok, reason = readback_verifier.verify(operation, op.targets[operation.field_id])
                if not ok:
                    failed = True
                    self._replace_result(op, operation, "verification_mismatch", reason)
        if failed:
            return _Outcome("partial" if any(r.status == "filled_verified" for r in op.results) else "failed", [],
                            "Filling stopped. Review the per-field results; nothing was submitted.")
        return _Outcome("completed" if done else "partial", [],
                        "Fields were filled and verified. Review the form. Submitting is a separate, explicitly confirmed step."
                        if done else "No field could be filled; see the per-field results.")

    # -- result helpers (browser thread, no lock needed except _transition) --

    @staticmethod
    def _result(operation: PlannedOperation, status: str, reason: str, *, attempted: bool = False) -> FieldResult:
        return FieldResult(field_id=operation.field_id, label=operation.label,
                           control_type=operation.control_type, status=status, reason=reason,  # type: ignore[arg-type]
                           attempted=attempted)

    def _mark_remaining(self, op: _Operation, remaining: list[PlannedOperation], reason: str) -> None:
        for operation in remaining:
            op.results.append(self._result(operation, "not_attempted", reason))

    def _mark_unattempted(self, op: _Operation, reason: str) -> None:
        recorded = {r.field_id for r in op.results}
        if op.plan is not None:
            for operation in op.plan.operations:
                if operation.field_id not in recorded:
                    op.results.append(self._result(operation, "not_attempted", reason))

    @staticmethod
    def _replace_result(op: _Operation, operation: PlannedOperation, status: str, reason: str) -> None:
        for index, existing in enumerate(op.results):
            if existing.field_id == operation.field_id:
                op.results[index] = existing.model_copy(update={"status": status, "reason": reason})

    def _conclude_fill(self, op: _Operation, outcome: _Outcome) -> None:
        """Runs on the request thread after the browser step returned."""
        if op.state in TERMINAL_STATES:
            return
        if outcome.kind in {"blocked", "cancelled"}:
            self._finish(op, outcome.kind, outcome.message, outcome.reasons)  # type: ignore[arg-type]
            return
        if op.state == "filling" and outcome.kind in {"completed", "partial"}:
            self._transition(op, "verification", "Verifying filled fields.")
        handoff = self._capture_handoff(op) if outcome.kind == "completed" else None
        if outcome.kind == "failed":
            self._finish(op, "failed", outcome.message, outcome.reasons, release=not self._page_usable(op))
        else:
            self._finish(op, outcome.kind, outcome.message, outcome.reasons, release=False)  # type: ignore[arg-type]
        op.handoff = handoff

    @staticmethod
    def _capture_handoff(op: _Operation) -> ExecutionHandoff | None:
        """Keep what the submission step needs (taken before ``wipe``), for a clean completed fill only."""
        if op.verified is None or op.plan is None or op.page is None or op.fingerprint is None:
            return None
        verified_ids = {r.field_id for r in op.results if r.status == "filled_verified"}
        operations = [o for o in op.plan.operations if o.field_id in verified_ids]
        return ExecutionHandoff(verified=op.verified, operations=operations, results=list(op.results), page=op.page,
                                fingerprint=op.fingerprint, page_title=op.page_title,
                                application_url=op.verified.application_url)

    @staticmethod
    def _page_usable(op: _Operation) -> bool:
        """Leave the browser open only if the worker is alive (the page is checked on its own thread)."""
        worker = op.worker
        if worker is None or not worker.is_open:
            return False
        page = op.page
        try:
            return bool(worker.call(lambda _s: page is not None and not page.is_closed(), timeout=10.0))
        except (WorkerClosedError, Exception):
            return False

    # -- view ----------------------------------------------------------------

    def _view(self, op: _Operation) -> ExecutionView:
        summary = _summarize(op.results) if op.results else None
        verified_all = (op.state == "completed" and summary is not None and summary.attempted > 0
                        and summary.attempted == summary.filled_verified
                        and summary.failed == 0 and summary.verification_mismatch == 0)
        return ExecutionView(
            execution_id=op.id, state=op.state, review_id=op.review_id, discovery_id=op.discovery_id,
            created_at=op.created_at, updated_at=op.updated_at, message=op.message,
            blocked_reasons=list(op.blocked_reasons), preview=op.preview, results=list(op.results),
            summary=summary, all_attempted_verified=verified_all,
            browser_open=self._page_alive(op), run_id=op.run_id,
        )


def _summarize(results: list[FieldResult]) -> ExecutionSummary:
    def count(status: str) -> int:
        return sum(1 for r in results if r.status == status)

    return ExecutionSummary(
        attempted=sum(1 for r in results if r.attempted), filled_verified=count("filled_verified"),
        skipped=count("skipped"), preexisting=count("preexisting_value_requires_review"),
        manual_required=count("manual_required"), unsupported=count("unsupported"), restricted=count("restricted"),
        failed=count("failed"), verification_mismatch=count("verification_mismatch"),
        not_attempted=count("not_attempted"),
    )


def _page_answers(page: Page) -> bool:
    """Runs on the browser thread: a closed page, or one whose browser is gone, does not answer."""
    if page.is_closed():
        return False
    try:
        page.title()  # read-only round trip; raises when the target or the browser is gone
    except Exception:  # noqa: BLE001
        return False
    return True


def _skip_like(operation: PlannedOperation, reason: str) -> SkippedField:
    return SkippedField(field_id=operation.field_id, label=operation.label,
                        control_type=operation.control_type, status="skipped", reason=reason)  # type: ignore[arg-type]


def _location(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    return (parsed.hostname or "").lower(), parsed.path.rstrip("/")


def _without_query(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
