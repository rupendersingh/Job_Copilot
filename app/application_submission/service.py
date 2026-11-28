"""Controlled, one-shot application submission (Milestone 9).

Authorized by the user on 2026-11-10 as a narrow amendment to the earlier "the user
always clicks submit" rule. Playwright may click the native submit control, but only
after the user explicitly authorizes THAT application on the local final-review screen.

State machine (``models.TRANSITIONS``)::

    preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting
        -> submitted | submission_unknown        (blocked | failed_before_submission before the click)

Guarantees
----------
* Nothing is reachable by page load, redirect, startup, a background task or the end of
  Milestone 8: ``prepare`` only inspects; ``confirm`` is the only route to a click, and it
  needs three explicit flags, the binding digest of the exact preview, and a fresh live
  inspection that reproduces that digest.
* Never trusts an earlier result: the approval, the page identity and structure, and every
  filled value are re-checked against the live browser immediately before the click.
* One shot. The in-memory state, the binding to a single awaiting preview, and an atomic
  database claim (partial UNIQUE index) allow at most one click per application, across
  double clicks, repeated callbacks, concurrent requests and restarts. After the click an
  unconfirmed result is ``submission_unknown`` and is never retried.
* ``submitted`` is recorded only with positive portal evidence.
* Only identifiers, company, title, URL (no query), timestamps, state, evidence reference and
  reason codes are persisted. No form values, credentials, HTML or screenshots.
"""

from __future__ import annotations

import hashlib
import hmac
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import urlparse
from uuid import uuid4

from playwright.sync_api import Page

from app.application_execution.approval_gate import ApprovalGateError, ApprovalProvider, verify_approval
from app.application_execution.browser_worker import BrowserWorker
from app.application_execution.service import (
    ApplicationExecutionService,
    ExecutionError,
    ExecutionHandoff,
)
from app.application_submission import inspection as inspect_module
from app.application_submission import outcome_verifier, submit_executor
from app.application_submission.models import (
    LOCKING_STATES,
    TERMINAL_STATES,
    TRANSITIONS,
    ConfirmSubmissionRequest,
    OutstandingItem,
    ReconcileRequest,
    SubmissionPreview,
    SubmissionRecord,
    SubmissionState,
    SubmissionView,
    UnresolvedField,
)
from app.application_submission.repository import (
    DuplicateSubmissionError,
    SubmissionRepository,
    SubmissionStoreError,
    application_key,
)
from app.form_discovery.dom_scan import scan_page
from app.form_discovery.models import RawPageScan

_NOT_VERIFIED_STATUSES = ("manual_required", "unsupported", "restricted", "preexisting_value_requires_review",
                          "skipped", "failed", "verification_mismatch", "not_attempted")


class SubmissionError(Exception):
    """Base class (the API layer maps these to HTTP codes)."""


class SubmissionNotFoundError(SubmissionError):
    """404."""


class SubmissionStateError(SubmissionError):
    """The request is not allowed in the current state, including a duplicate request (409)."""


class SubmissionBusyError(SubmissionError):
    """A submission is being prepared or is in flight (409)."""


class ConfirmationRequiredError(SubmissionError):
    """An explicit acknowledgement is missing (409)."""


class ManualAttestationRequiredError(ConfirmationRequiredError):
    """A required field that JobCopilot did not fill has not been attested as completed by the user (409)."""


class ConfirmationMismatchError(SubmissionError):
    """The confirmation does not belong to this exact preview (409)."""


class _Provider(Protocol):
    def __call__(self) -> ApprovalProvider: ...


# --------------------------------------------------------------------------
# Guards kept as small module-level functions so tests can prove they matter.
# --------------------------------------------------------------------------


def confirmation_problem(op: "_Op", request: ConfirmSubmissionRequest) -> SubmissionError | None:
    """The explicit user authorization. ``None`` only if every acknowledgement, the binding digest and
    the attestation of every unresolved required field are present."""
    if not (request.confirm_reviewed and request.confirm_target_correct and request.confirm_submit):
        return ConfirmationRequiredError(
            "Submission needs all three explicit confirmations: reviewed, target correct, and the submit action.")
    if not hmac.compare_digest(request.binding_digest.encode(), op.binding_digest.encode()):
        return ConfirmationMismatchError("This confirmation does not belong to the current preview. Review it again.")
    attested, required = set(request.attested_manual_fields), set(op.unresolved_keys)
    if attested - required:
        return ConfirmationMismatchError("The confirmation names a field that is not part of this review.")
    if required - attested:
        return ManualAttestationRequiredError(
            "Every required field JobCopilot did not fill must be completed by you and attested before submission.")
    return None


class _Op:
    def __init__(self, execution_id: str, review_id: str, application_url: str, key: str, now: datetime) -> None:
        self.id = f"submission_{uuid4().hex}"
        self.execution_id, self.review_id, self.application_url, self.key = execution_id, review_id, application_url, key
        self.created_at = self.updated_at = now
        self.state: SubmissionState = "preparing"
        self.history: list[str] = ["preparing"]
        self.message = "Checking the live page and the approval."
        self.reasons: list[str] = []
        self.preview: SubmissionPreview | None = None
        self.binding_digest = ""
        self.unresolved_keys: list[str] = []
        self.company: str | None = None
        self.job_title: str | None = None
        self.verified_count = 0
        self.attempt_at: datetime | None = None
        self.evidence_type: str | None = None
        self.evidence_ref: str | None = None
        self.attested_count = 0
        self.claimed = False  # set under the lock, immediately before the one click
        self.abandoned = False  # the caller gave up waiting; the browser step must not claim or click


class _Out:
    def __init__(self, kind: str, reasons: list[str] | None = None, message: str = "", *,
                 evidence: tuple[str, str] | None = None) -> None:
        self.kind = kind  # blocked | submitted | unknown
        self.reasons = reasons or []
        self.message = message
        self.evidence = evidence


class ApplicationSubmissionService:
    def __init__(
        self,
        executions: ApplicationExecutionService,
        get_provider: Callable[[], ApprovalProvider],
        repository: SubmissionRepository,
        *,
        scanner: Callable[[Page], RawPageScan] = scan_page,
        clock: Callable[[], datetime] | None = None,
        outcome_timeout_s: float = 20.0,
        call_timeout_s: float = 120.0,
        tracker: Callable[[], object | None] | None = None,
    ) -> None:
        self._executions = executions
        # Milestone 10 hook: ``tracker()`` returns the tracking service, notified when a review starts and on
        # every state change. Notification only; a tracking failure never changes the submission flow.
        self._tracker = tracker
        self._get_provider = get_provider
        self._repo = repository
        self._scanner = scanner
        self._clock = clock or (lambda: datetime.now(UTC))
        self._outcome_timeout_s = outcome_timeout_s
        self._call_timeout_s = call_timeout_s
        self._lock = threading.RLock()
        self._ops: dict[str, _Op] = {}
        self._active: _Op | None = None
        executions.set_submission_busy_probe(self._busy_for_execution)

    # ------------------------------------------------------------------ API

    def prepare(self, execution_id: str) -> SubmissionView:
        """Re-verify everything against the live browser and build the final review. Never clicks."""
        try:
            handoff, worker = self._executions.handoff(execution_id)
        except ExecutionError as error:
            raise SubmissionStateError(str(error)) from error
        key = application_key(handoff.application_url)
        with self._lock:
            locked = self._repo.locking_record(key)
            if locked is not None:
                raise DuplicateSubmissionError(locked.state)
            active = self._active
            if active is not None and active.state in {"preparing", "submitting"}:
                raise SubmissionBusyError("Another submission is being prepared or sent; only one runs at a time.")
            if active is not None and active.state not in TERMINAL_STATES:
                self._finish_unclaimed(active, "cancelled", "Superseded by a new preparation.", ["superseded"])
            op = _Op(execution_id, handoff.verified.artifact.review_id, _without_query(handoff.application_url), key,
                     self._now())
            self._ops[op.id] = op
            self._active = op
            self._repo.insert(self._record(op))
            self._track(lambda t: t.submission_started(op.execution_id, op.id, op.created_at))

        try:
            fresh = verify_approval(self._get_provider(), handoff.verified.artifact)
            if fresh.artifact.token != handoff.verified.artifact.token:
                raise ApprovalGateError("approval_changed")
        except ApprovalGateError as error:
            return self._block(op, [error.reason], "The approval is no longer valid. Run a new review.")

        try:
            result = worker.call(lambda _s: inspect_module.inspect(handoff.page, handoff, self._scanner),
                                 timeout=self._call_timeout_s)
        except Exception as error:
            return self._fail_before(op, f"The browser step failed ({type(error).__name__}).")
        if not result.ok:
            return self._block(op, result.problems, result.message)

        with self._lock:
            op.company, op.job_title, op.verified_count = result.company, result.job_title, result.verified_count
            self._repo.set_identity(op.id, op.company, op.job_title, op.verified_count)
            self._transition(op, "ready_for_submission", "Every pre-submission gate passed.")
            self._repo.update_state(op.id, "ready_for_submission", self._now())
            op.unresolved_keys = [item.attest_key for item in result.unresolved]
            assert result.control is not None
            op.binding_digest = self._binding(op, handoff, result)
            op.preview = self._preview(op, handoff, result)
            self._transition(op, "awaiting_final_confirmation",
                             "Review the application below. Nothing has been submitted.")
            self._repo.update_state(op.id, "awaiting_final_confirmation", self._now())  # the claim needs this row state
            return self._view(op)

    def view(self, submission_id: str) -> SubmissionView:
        """Read-only. Loading or refreshing a page never inspects the browser, claims or submits anything."""
        with self._lock:
            return self._view(self._get(submission_id))

    def confirm(self, submission_id: str, request: ConfirmSubmissionRequest) -> SubmissionView:
        """The one route to a click. At most one native submit click is ever made for an application."""
        with self._lock:
            op = self._get(submission_id)
            if op.state != "awaiting_final_confirmation":
                raise SubmissionStateError(f"A submission cannot be confirmed from state '{op.state}'.")
            problem = confirmation_problem(op, request)
            if problem is not None:
                raise problem
            locked = self._repo.locking_record(op.key)
            if locked is not None:
                raise DuplicateSubmissionError(locked.state)
            try:
                handoff, worker = self._executions.handoff(op.execution_id)
                fresh = verify_approval(self._get_provider(), handoff.verified.artifact)
                if fresh.artifact.token != handoff.verified.artifact.token:
                    raise ApprovalGateError("approval_changed")
            except ApprovalGateError as error:
                self._finish_unclaimed(op, "blocked", "The approval is no longer valid. Run a new review.", [error.reason])
                return self._view(op)
            except ExecutionError as error:
                self._finish_unclaimed(op, "failed_before_submission", str(error), ["page_not_open"], release=True)
                return self._view(op)
            op.attested_count = len(request.attested_manual_fields)
            attested = set(request.attested_manual_fields)
            self._transition(op, "submitting", "Final check, then one native submit click. Do not close this page.")

        try:
            outcome = worker.call(lambda _s: self._final_step(op, handoff, attested), timeout=self._call_timeout_s)
        except Exception as error:
            with self._lock:
                op.abandoned = True  # a late browser step must not claim or click any more
                claimed = op.claimed
            if claimed:
                outcome = _Out("unknown", ["browser_error_after_click"],
                               f"The result of the click is uncertain ({type(error).__name__}).")
            else:
                outcome = _Out("failed_before", ["browser_error"], f"The browser step failed ({type(error).__name__}).")
        with self._lock:
            self._conclude(op, outcome, handoff)
            return self._view(op)

    def cancel(self, submission_id: str) -> SubmissionView:
        """Cancel the review before submission; afterwards it only releases the browser window."""
        with self._lock:
            op = self._get(submission_id)
            if op.state in {"preparing", "submitting"}:
                raise SubmissionBusyError("A submission is in progress and cannot be cancelled now.")
            if op.state not in TERMINAL_STATES:
                self._finish_unclaimed(op, "cancelled", "The submission was cancelled. Nothing was sent.", [], release=True)
            else:
                self._executions.release_handoff(op.execution_id, close_browser=True)
                op.message = op.message + " The browser was released."
            return self._view(op)

    def reconcile(self, submission_id: str, request: ReconcileRequest) -> SubmissionView:
        """The user's explicit decision about a ``submission_unknown`` result after inspecting the portal."""
        with self._lock:
            op = self._get(submission_id)
            if op.state != "submission_unknown":
                raise SubmissionStateError("Only a submission whose result is unknown can be reconciled.")
            if not request.confirm:
                raise ConfirmationRequiredError("Confirm that you checked the portal or your confirmation email.")
            now = self._now()
            try:
                self._repo.reconcile(op.id, request.outcome, now)
            except SubmissionStoreError as error:
                raise SubmissionStateError(str(error)) from error
            self._transition(op, request.outcome, "Recorded from your own report; it is not portal evidence."
                             if request.outcome == "submitted" else "Recorded as not submitted, from your report.",
                             ["user_reconciled"])
            if request.outcome == "submitted":
                op.evidence_type, op.evidence_ref = "user_reconciled", "user_report"
            self._executions.release_handoff(op.execution_id, close_browser=True)
            return self._view(op)

    def record(self, submission_id: str) -> SubmissionRecord | None:
        return self._repo.get(submission_id)

    def shutdown(self) -> None:
        """Nothing runs in the background; this only drops in-memory state."""
        with self._lock:
            for op in self._ops.values():
                if op.state not in TERMINAL_STATES and op.state not in {"submitting"}:
                    try:
                        self._finish_unclaimed(op, "cancelled", "Application shutdown.", ["shutdown"])
                    except Exception:
                        pass

    # ------------------------------------------------------------ internals

    def _now(self) -> datetime:
        return self._clock().astimezone(UTC).replace(microsecond=0)

    def _get(self, submission_id: str) -> _Op:
        op = self._ops.get(submission_id)
        if op is None:
            op = self._restore(submission_id)
        if op is None:
            raise SubmissionNotFoundError("Submission not found. It may have been lost in a restart.")
        return op

    def _restore(self, submission_id: str) -> _Op | None:
        """Milestone 11: make a persisted *terminal* outcome row viewable after a restart.

        Only rows in a terminal state are restored, so a ``submission_unknown`` left by an interrupted
        attempt can be reconciled by the user (before this, it could only be reconciled while the
        in-memory review of the previous process existed, and the application stayed locked for ever).
        Nothing in flight is resumed: no preview, no browser, no confirmation is possible from a
        restored row, and a restored row never leads to a click.
        """
        record = self._repo.get(submission_id)
        if record is None or record.state not in TERMINAL_STATES:
            return None
        with self._lock:
            existing = self._ops.get(submission_id)
            if existing is not None:
                return existing
            op = _Op(record.execution_id, record.review_id, record.application_url, record.application_key,
                     record.created_at)
            op.id = record.submission_id
            op.state = record.state
            op.history = ["restored", record.state]
            op.updated_at = record.updated_at
            op.company, op.job_title = record.company, record.job_title
            op.verified_count, op.attested_count = record.verified_filled_count, record.manual_attested_count
            op.attempt_at, op.evidence_type, op.evidence_ref = record.attempt_at, record.evidence_type, record.evidence_ref
            op.reasons = record.reason.split(",") if record.reason else []
            op.claimed = record.state in LOCKING_STATES
            op.message = ("Restored from the local record after a restart; the browser of that attempt is gone. "
                          + ("Do NOT submit again: check the portal or your confirmation email, then record what you found."
                             if record.state == "submission_unknown" else "Nothing can be resumed from this record."))
            self._ops[op.id] = op
            return op

    def _busy_for_execution(self, execution_id: str) -> bool:
        # No lock: the execution service calls this while holding its own lock (lock-order safety).
        return any(o.execution_id == execution_id and o.state in {"preparing", "submitting"}
                   for o in list(self._ops.values()))

    def _transition(self, op: _Op, state: SubmissionState, message: str, reasons: list[str] | None = None) -> None:
        with self._lock:
            if state not in TRANSITIONS[op.state]:
                raise RuntimeError(f"Illegal submission transition {op.state} -> {state}.")
            op.state = state
            op.history.append(state)
            op.message = message
            op.updated_at = self._now()
            self._track(lambda t: t.submission_state(op.execution_id, op.id, state, list(reasons or []), op.updated_at))

    def _track(self, call: Callable[[object], object]) -> None:
        """Notify the Milestone 10 tracker, if any. It can never block, retry or cause a click."""
        tracker = self._tracker() if self._tracker is not None else None
        if tracker is None:
            return
        try:
            call(tracker)
        except Exception:  # noqa: BLE001 - an audit-trail failure must not change the submission flow
            return

    def _record(self, op: _Op) -> SubmissionRecord:
        return SubmissionRecord(
            submission_id=op.id, execution_id=op.execution_id, review_id=op.review_id, application_key=op.key,
            application_url=op.application_url, company=op.company, job_title=op.job_title, state=op.state,
            created_at=op.created_at, updated_at=op.updated_at, verified_filled_count=op.verified_count)

    def _finish_unclaimed(self, op: _Op, state: SubmissionState, message: str, reasons: list[str], *,
                          release: bool = False) -> None:
        """End a submission that never reached the click (blocked, failed before submission, cancelled)."""
        with self._lock:
            self._transition(op, state, message, reasons)
            op.reasons = list(reasons)
            try:
                self._repo.update_state(op.id, state, self._now(), reason=",".join(reasons) or None,
                                        attested=op.attested_count)
            except SubmissionStoreError:
                pass  # the in-memory outcome stands; nothing was clicked
            if release:
                self._executions.release_handoff(op.execution_id, close_browser=True)

    def _block(self, op: _Op, reasons: list[str], message: str) -> SubmissionView:
        # The browser window stays open: the user may need it to handle a gate or fix the page, and a new
        # preparation re-inspects everything.
        with self._lock:
            self._finish_unclaimed(op, "blocked", message, reasons)
            return self._view(op)

    def _fail_before(self, op: _Op, message: str) -> SubmissionView:
        with self._lock:
            self._finish_unclaimed(op, "failed_before_submission", message, ["browser_error"], release=True)
            return self._view(op)

    # -- browser-thread work ---------------------------------------------------

    def _final_step(self, op: _Op, handoff: ExecutionHandoff, attested: set[str]) -> _Out:
        """Runs on the browser thread: fresh inspection, digest check, claim, ONE click, evidence."""
        page = handoff.page
        result = inspect_module.inspect(page, handoff, self._scanner, attested=attested)
        if not result.ok:
            return _Out("blocked", result.problems, result.message)
        assert result.control is not None
        fresh_digest = self._binding(op, handoff, result)
        if not hmac.compare_digest(fresh_digest.encode(), op.binding_digest.encode()):
            return _Out("blocked", ["page_changed_since_review"],
                        "The page changed since you reviewed it. Your confirmation no longer applies; review again.")

        with self._lock:  # claim and click are one atomic decision with respect to a timeout giving up
            if op.abandoned:
                return _Out("blocked", ["abandoned"], "The step was abandoned before the click.")
            try:
                self._repo.claim_attempt(op.id, self._now(), op.attested_count)
            except DuplicateSubmissionError:
                return _Out("blocked", ["duplicate_submission"], "This application already has a submission attempt.")
            except Exception:
                return _Out("failed_before", ["store_error"], "The attempt could not be recorded; nothing was sent.")
            op.claimed = True
            op.attempt_at = self._now()

        before_url = page.url
        try:
            submit_executor.click_once(result.control)  # the one and only click
        except Exception:
            return _Out("unknown", ["click_error_or_timeout"], "The click did not complete cleanly; the result is unknown.")
        try:
            evidence = outcome_verifier.find_evidence(page, before_url=before_url, timeout_s=self._outcome_timeout_s)
        except Exception:
            return _Out("unknown", ["browser_lost_after_click"], "The browser was lost after the click; the result is unknown.")
        if isinstance(evidence, outcome_verifier.Evidence):
            return _Out("submitted", evidence=(evidence.kind, evidence.reference))
        return _Out("unknown", [evidence.reason], "No positive confirmation from the portal was observed.")

    def _conclude(self, op: _Op, outcome: _Out, handoff: ExecutionHandoff) -> None:
        """Runs on the request thread after the browser step returned. Never clicks."""
        now = self._now()
        if outcome.kind == "blocked":
            self._finish_unclaimed(op, "blocked", outcome.message, outcome.reasons)
        elif outcome.kind == "failed_before":
            self._finish_unclaimed(op, "failed_before_submission", outcome.message, outcome.reasons, release=True)
        elif outcome.kind == "submitted":
            assert outcome.evidence is not None
            op.evidence_type, op.evidence_ref = outcome.evidence
            try:
                self._repo.finish_attempt(op.id, "submitted", now, evidence_type=op.evidence_type,
                                          evidence_ref=op.evidence_ref)
            except SubmissionStoreError:
                pass  # the row stays 'submitting' and becomes submission_unknown at restart; never a retry
            self._transition(op, "submitted", "The portal confirmed the submission.")
            self._executions.release_handoff(op.execution_id, close_browser=True)
        else:
            reason = ",".join(outcome.reasons) or "unknown"
            try:
                self._repo.finish_attempt(op.id, "submission_unknown", now, reason=reason)
            except SubmissionStoreError:
                pass
            op.reasons = list(outcome.reasons)
            self._transition(op, "submission_unknown",
                             "The portal did not confirm the submission. Do NOT submit again: check the portal or "
                             "your confirmation email, then record what you found.", list(outcome.reasons))
            # Keep the window for inspection, but drop the in-memory candidate values.
            self._executions.release_handoff(op.execution_id, close_browser=False)

    # -- view and preview ----------------------------------------------------

    def _binding(self, op: _Op, handoff: ExecutionHandoff, result: inspect_module.Inspection) -> str:
        assert result.control is not None
        return inspect_module.binding_digest(
            submission_id=op.id, execution_id=op.execution_id, review_id=op.review_id,
            token_digest=hashlib.sha256(handoff.verified.artifact.token.encode()).hexdigest(), app_key=op.key,
            company=result.company, job_title=result.job_title, fingerprint=result.fingerprint,
            unresolved_keys=[item.attest_key for item in result.unresolved], control_name=result.control.name,
            control_form_index=result.control.form_index, verified_count=result.verified_count,
            form_action_host=result.control.form_action_host)

    def _preview(self, op: _Op, handoff: ExecutionHandoff, result: inspect_module.Inspection) -> SubmissionPreview:
        assert result.control is not None
        upload = next((o for o in handoff.operations if o.action == "upload" and o.resume), None)
        has_file_field = bool(result.live and any(f.control_type == "file" and f.discovery_status != "informational"
                                                  for f in result.live.fields))
        attached = ", ".join(item.label or "(no label)" for item in result.removed_files)
        if upload is not None and upload.resume is not None:
            resume = f"uploaded and verified: {upload.resume.filename}"
            if attached:
                resume += f"; attached by you, not inspected by JobCopilot: {attached}"
        elif attached:
            resume = (f"attached by you, not inspected by JobCopilot: {attached} "
                      "(the portal replaced the file field after the upload)")
        elif has_file_field:
            resume = "not uploaded by JobCopilot (a file field exists; attach it yourself if needed)"
        else:
            resume = "no file field on the form"
        outstanding = [OutstandingItem(label=r.label, control_type=r.control_type, status=r.status, reason=r.reason)
                       for r in handoff.results if r.status in _NOT_VERIFIED_STATUSES]
        warnings = [f"Page warning: {code}." for code in result.warnings]
        warnings.append("Values you entered yourself cannot be inspected by JobCopilot; they count only as your attestation.")
        if any(u.reason == "restricted" for u in result.unresolved):
            warnings.append("Restricted questions (work authorization, sponsorship, demographics and similar) "
                            "are never answered by JobCopilot.")
        parsed = urlparse(op.application_url)
        return SubmissionPreview(
            company=result.company, job_title=result.job_title, application_url=op.application_url,
            destination=f"{parsed.hostname}{parsed.path}", form_action_host=result.control.form_action_host,
            submit_control_label=result.control.name, verified_filled_count=result.verified_count,
            resume_status=resume,
            unresolved_required=[UnresolvedField(attest_key=u.attest_key, label=u.field.label,
                                                 control_type=u.field.control_type, reason=u.reason)  # type: ignore[arg-type]
                                 for u in result.unresolved],
            outstanding=outstanding, warnings=warnings, page_fingerprint_prefix=result.fingerprint[:16],
            binding_digest=op.binding_digest)

    def _view(self, op: _Op) -> SubmissionView:
        worker_open = self._executions.browser_open(op.execution_id)
        return SubmissionView(
            submission_id=op.id, execution_id=op.execution_id, review_id=op.review_id, state=op.state,
            created_at=op.created_at, updated_at=op.updated_at, message=op.message, reasons=list(op.reasons),
            preview=op.preview if op.state == "awaiting_final_confirmation" else None, company=op.company,
            job_title=op.job_title, application_url=op.application_url, attempt_at=op.attempt_at,
            evidence_type=op.evidence_type, evidence_ref=op.evidence_ref,  # type: ignore[arg-type]
            browser_open=worker_open, manual_attested_count=op.attested_count)


def _without_query(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


__all__ = [
    "ApplicationSubmissionService",
    "ConfirmationMismatchError",
    "ConfirmationRequiredError",
    "DuplicateSubmissionError",
    "ManualAttestationRequiredError",
    "SubmissionBusyError",
    "SubmissionError",
    "SubmissionNotFoundError",
    "SubmissionStateError",
    "confirmation_problem",
]
