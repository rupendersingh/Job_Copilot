"""Milestone 11 reliability tests: browser lifecycle, workflow recovery, and access-gate handoffs.

Every browser test uses real Chromium against synthetic pages served through Playwright request
routing at a fake Greenhouse URL, with the Milestone 9 local receiver counting form POSTs. No external
network is used, no real employer is contacted, and candidate data is synthetic. These tests cover the
scenarios the accepted suites did not: a browser window closed by the user at each stage, shutdown and
navigation failures, worker timeouts during verification and filling, a network failure at start, a
persisted ``submission_unknown`` that outlives the process, a store failure after the click, and the
wizard / iframe / custom-control / invisible-CAPTCHA handoffs.
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
import test_application_execution as m8
import test_application_submission as m9
from app.application_execution import fill_executor
from app.application_execution.browser_worker import BrowserWorker, WorkerClosedError
from app.application_execution.service import ExecutionStateError, _page_answers
from app.application_submission.models import SubmissionRecord
from app.application_submission.repository import SubmissionRepository, application_key
from app.application_submission.service import ApplicationSubmissionService, SubmissionStateError
from app.application_tracking.models import TERMINAL_STATES as RUN_TERMINAL
from app.application_tracking.models import TRANSITIONS as RUN_TRANSITIONS
from app.application_tracking.models import UserReportRequest
from app.application_tracking.repository import TrackingRepository
from app.application_tracking.service import ApplicationTrackingService
from app.browser.browser_session import BrowserSession, BrowserShutdownError
from app.form_discovery.service import FormDiscoveryService
from test_application_execution import SECRETS, URL, make_env, page

HTML = {"accept": "text/html"}


def close_browser(service) -> None:
    """Close the whole browser of the active operation from inside Chromium's own control flow, as a
    user closing the window does. Runs on the worker thread so Playwright observes the close."""
    op = service._active
    op.worker.call(lambda session: session._browser.close(), timeout=20)


def cap_worker_timeouts(monkeypatch, seconds: float) -> None:
    """The accepted services use fixed 120 s / 300 s worker timeouts; tests cap them without changing code."""
    original = BrowserWorker.call

    def capped(self, function, timeout=180.0):
        return original(self, function, timeout=min(timeout, seconds))

    monkeypatch.setattr(BrowserWorker, "call", capped)


# ==========================================================================
# Browser closed by the user
# ==========================================================================


def test_closed_window_before_confirmation_fails_closed_and_is_reported_closed(tmp_path: Path, monkeypatch) -> None:
    s = m9.build(tmp_path, monkeypatch)
    try:
        view = s.env.start()
        assert view.state == "awaiting_execution_confirmation" and view.browser_open
        close_browser(s.env.service)
        assert s.env.service.browser_open(view.execution_id) is False
        after = s.env.service.view(view.execution_id)
        assert after.state == "failed" and after.blocked_reasons == ["browser_closed"] and not after.browser_open
        with pytest.raises(ExecutionStateError):
            s.env.confirm(view)
        assert not after.results and s.site.posts == []
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_closed_window_after_completed_fill_is_detected_and_no_submission_can_start(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "jobcopilot.sqlite3"
    tracking_repo = TrackingRepository(db)
    tracking_repo.initialize()
    tracking = ApplicationTrackingService(tracking_repo)
    monkeypatch.setattr(m8, "Site", m9.SubmitSite)
    env = make_env(tmp_path, page(probe=False), tracker=lambda: tracking)
    tracking._browser_probe = env.service.browser_open
    repo = SubmissionRepository(tmp_path / "s.sqlite3")
    repo.initialize()
    subs = ApplicationSubmissionService(env.service, lambda: env.review, repo, scanner=m8.fast_scan, clock=env.clock)
    try:
        done = env.confirm(env.start())
        assert done.state == "completed" and done.browser_open
        assert tracking.detail(done.run_id).browser_open is True
        close_browser(env.service)
        assert env.service.browser_open(done.execution_id) is False
        after = env.service.view(done.execution_id)
        assert after.state == "completed" and not after.browser_open  # results are kept; the window is gone
        assert tracking.detail(done.run_id).browser_open is False
        with pytest.raises(SubmissionStateError, match="no longer open"):
            subs.prepare(done.execution_id)
        assert repo.list_all() == [] and env.site.posts == []  # no review row, nothing sent
        with pytest.raises(ExecutionStateError):
            env.service.handoff(done.execution_id)
    finally:
        subs.shutdown(); env.service.shutdown()


def test_closed_window_during_final_review_fails_before_submission(tmp_path: Path, monkeypatch) -> None:
    s = m9.build(tmp_path, monkeypatch)
    try:
        done, prepared = m9.ready_attested(s)
        assert prepared.state == "awaiting_final_confirmation" and prepared.browser_open
        close_browser(s.env.service)
        assert s.subs.view(prepared.submission_id).browser_open is False
        result = s.subs.confirm(prepared.submission_id, m9.request_for(prepared))
        assert result.state == "failed_before_submission" and result.reasons == ["page_not_open"]
        assert s.repo.get(prepared.submission_id).state == "failed_before_submission"
        assert s.repo.locking_record(application_key(URL)) is None  # nothing was claimed
        assert s.site.posts == []
        with pytest.raises(SubmissionStateError):  # no second attempt from the dead review
            s.subs.confirm(prepared.submission_id, m9.request_for(prepared))
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_a_browser_in_use_is_reported_open_and_never_closed_by_a_probe(env: m8.Env, monkeypatch) -> None:
    started, release = threading.Event(), threading.Event()
    real = fill_executor.execute

    def slow(operation, target):
        started.set()
        release.wait(20)
        real(operation, target)

    monkeypatch.setattr(fill_executor, "execute", slow)
    view = env.start()
    result: dict = {}
    thread = threading.Thread(target=lambda: result.update(view=env.confirm(view)))
    thread.start()
    try:
        assert started.wait(20)
        worker = env.service._active.worker
        assert worker.probe(lambda _s: True) is None  # busy: the probe does not queue behind the fill
        assert env.service.browser_open(view.execution_id) is True
    finally:
        release.set()
        thread.join(60)
    assert result["view"].state == "completed" and result["view"].browser_open
    env.service.cancel(view.execution_id)


def test_page_answers_treats_a_dead_target_as_closed() -> None:
    class Closed:
        def is_closed(self):
            return True

    class Gone:
        def is_closed(self):
            return False  # the close event has not been delivered yet (stale flag)

        def title(self):
            raise RuntimeError("Target page, context or browser has been closed")

    class Alive:
        def is_closed(self):
            return False

        def title(self):
            return "Job Application for QA Engineer at Example Co"

    assert _page_answers(Closed()) is False and _page_answers(Gone()) is False and _page_answers(Alive()) is True


# ==========================================================================
# Shutdown failure, navigation timeout, worker timeouts, network failure
# ==========================================================================


def test_shutdown_failure_is_typed_and_does_not_break_release(tmp_path: Path) -> None:
    class StubbornContext:
        def close(self):
            raise RuntimeError("context refused to close")

    class Stubborn(BrowserSession):
        def __enter__(self):
            super().__enter__()
            real_context = self._context
            self._real_context = real_context
            self._context = StubbornContext()  # type: ignore[assignment]
            return self

    with pytest.raises(BrowserShutdownError):
        with Stubborn():
            pass  # the browser and the Playwright runtime are still released; the error is typed

    worker = BrowserWorker(Stubborn)
    worker.start()
    worker.close()  # the worker swallows the shutdown error and still ends
    assert not worker.is_open
    with pytest.raises(WorkerClosedError):
        worker.call(lambda _s: True)


def test_navigation_timeout_is_a_failed_operation_and_releases_resources(tmp_path: Path) -> None:
    class Hanging(m8.Site):
        def handler(self, route, request) -> None:
            pass  # never answer the application page: the navigation times out

    env = make_env(tmp_path)
    env.site.__class__ = Hanging

    class Quick(BrowserSession):
        def __init__(self, **kwargs):
            kwargs["timeout_ms"] = 1_500
            super().__init__(**kwargs)

        def __enter__(self):
            super().__enter__()
            self._context.route("**/*", env.site.handler)
            env.sessions.append(self)
            return self

    env.service._session_factory = Quick
    try:
        started = time.monotonic()
        view = env.start()
        assert time.monotonic() - started < 30
        assert view.state == "failed" and view.blocked_reasons == ["browser_error"] and not view.browser_open
        assert env.sessions[-1]._context is None  # released
    finally:
        env.service.shutdown()


def test_worker_timeout_during_page_verification_is_failed_and_released(env: m8.Env, monkeypatch) -> None:
    cap_worker_timeouts(monkeypatch, 2.0)

    def slow_scan(page_):
        time.sleep(4)
        return m8.fast_scan(page_)

    env.service._scanner = slow_scan
    view = env.start()
    assert view.state == "failed" and view.blocked_reasons == ["browser_error"] and not view.browser_open
    assert view.preview is None and not view.results
    assert env.sessions[-1]._context is None


def test_worker_timeout_during_filling_is_failed_never_completed(env: m8.Env, monkeypatch) -> None:
    cap_worker_timeouts(monkeypatch, 2.0)
    real = fill_executor.execute
    calls: list[str] = []

    def slow_first(operation, target):
        calls.append(operation.field_id)
        if len(calls) == 1:
            time.sleep(4)
        real(operation, target)

    monkeypatch.setattr(fill_executor, "execute", slow_first)
    view = env.start()
    done = env.confirm(view)
    assert done.state == "failed" and done.blocked_reasons == ["browser_error"]
    assert done.all_attempted_verified is False
    assert {r.reason for r in done.results if r.status == "not_attempted"} >= {"stopped_after_failure"}
    with pytest.raises(ExecutionStateError):  # nothing is retried
        env.confirm(view)
    time.sleep(5)  # the overrunning step stops at the next field (cancel flag) and never reports success
    assert env.service.view(view.execution_id).state == "failed"
    assert len(calls) <= 2


def test_network_failure_at_start_is_failed_and_released(tmp_path: Path) -> None:
    class Offline(m8.Site):
        def handler(self, route, request) -> None:
            route.abort("connectionfailed")

    env = make_env(tmp_path)
    env.site.__class__ = Offline
    try:
        view = env.start()
        assert view.state == "failed" and view.blocked_reasons == ["browser_error"] and not view.browser_open
        assert env.sessions[-1]._context is None
    finally:
        env.service.shutdown()


# ==========================================================================
# Persisted submission_unknown across a restart; store failure after the click
# ==========================================================================


def test_persisted_submission_unknown_survives_a_restart_and_only_the_user_reconciles_it(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "jobcopilot.sqlite3"
    subs_repo = SubmissionRepository(db)
    subs_repo.initialize()
    tracking_repo = TrackingRepository(db)
    tracking_repo.initialize()
    tracking = ApplicationTrackingService(tracking_repo, submissions=subs_repo)
    now = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)

    # Process 1: a tracked run reaches the confirmed click, the row is claimed, then the process dies.
    run_id = tracking.execution_started(execution_id="execution_1", review_id="review_1", discovery_id="discovery_1",
                                        application_url=URL, page_title=m8.TITLE, at=now)
    for state in ("page_verification", "awaiting_execution_confirmation", "filling", "verification", "completed"):
        tracking.execution_state("execution_1", state, [], now)
    subs_repo.insert(SubmissionRecord(submission_id="submission_1", execution_id="execution_1", review_id="review_1",
                                      application_key=application_key(URL), application_url=URL, company="Example Co",
                                      job_title="QA Engineer", state="preparing", created_at=now, updated_at=now))
    tracking.submission_started("execution_1", "submission_1", now)
    subs_repo.update_state("submission_1", "awaiting_final_confirmation", now)
    tracking.submission_state("execution_1", "submission_1", "awaiting_final_confirmation", [], now)
    subs_repo.claim_attempt("submission_1", now, 0)
    tracking.submission_state("execution_1", "submission_1", "submitting", [], now)
    assert tracking_repo.get(run_id).workflow_state == "submission_confirmed"

    # Process 2: startup recovery, as the FastAPI lifespan does it.
    repo2 = SubmissionRepository(db)
    assert repo2.initialize() == 1
    tracking_repo2 = TrackingRepository(db)
    assert tracking_repo2.initialize() == 1
    assert repo2.get("submission_1").state == "submission_unknown"
    assert tracking_repo2.get(run_id).workflow_state == "interrupted"
    assert repo2.locking_record(application_key(URL)) is not None  # the application is locked until reconciled
    tracking2 = ApplicationTrackingService(tracking_repo2, submissions=repo2)
    executions = m8.ApplicationExecutionService(lambda: None, lambda: None)
    subs2 = ApplicationSubmissionService(executions, lambda: None, repo2, tracker=lambda: tracking2)

    # The row is viewable without the lost in-memory review; nothing can be confirmed or clicked from it.
    restored = subs2.view("submission_1")
    assert restored.state == "submission_unknown" and restored.preview is None and not restored.browser_open
    assert "Do NOT submit again" in restored.message
    with pytest.raises(SubmissionStateError):
        subs2.confirm("submission_1", m9.ConfirmSubmissionRequest(confirm_reviewed=True, confirm_target_correct=True,
                                                                  confirm_submit=True))
    with pytest.raises(m9.ConfirmationRequiredError):
        subs2.reconcile("submission_1", m9.ReconcileRequest(outcome="not_submitted", confirm=False))
    with pytest.raises(m9.SubmissionNotFoundError):  # an unknown id is never restored
        subs2.view("submission_nope")

    # The pages: the history links to the submission screen, which shows the reconcile form for the restored row.
    monkeypatch.setattr(main_module, "application_submission_service", subs2)
    monkeypatch.setattr(main_module, "application_tracking_service", tracking2)
    client = TestClient(main_module.app)
    history = client.get("/applications", headers=HTML)
    assert history.status_code == 200 and "/submissions/submission_1" in history.text and "interrupted" in history.text
    detail = client.get(f"/applications/{run_id}", headers=HTML)
    assert detail.status_code == 200 and "/submissions/submission_1" in detail.text
    screen = client.get("/submissions/submission_1", headers=HTML)
    assert screen.status_code == 200 and "Reconcile the outcome yourself" in screen.text
    assert "Restored from the local record" in screen.text and "final-submit" not in screen.text
    assert client.post("/submissions/submission_1/confirm", json={
        "confirm_reviewed": True, "confirm_target_correct": True, "confirm_submit": True}).status_code == 409

    # The user reconciles it as not submitted: the row, the lock and the tracked run all follow.
    reconciled = client.post("/submissions/submission_1/reconcile", data={"outcome": "not_submitted", "confirm": "yes"},
                             follow_redirects=True, headers=HTML)
    assert reconciled.status_code == 200 and "not submitted" in reconciled.text
    assert repo2.get("submission_1").state == "not_submitted"
    assert repo2.locking_record(application_key(URL)) is None  # the application is free for a new full review
    run = tracking_repo2.get(run_id)
    assert run.workflow_state == "not_submitted" and run.last_reason == "user_reconciled"
    assert tracking2.last_error is None
    assert [e.to_state for e in tracking_repo2.events(run_id)][-2:] == ["interrupted", "not_submitted"]
    with pytest.raises(SubmissionStateError):  # reconciled once
        subs2.reconcile("submission_1", m9.ReconcileRequest(outcome="submitted", confirm=True))


def test_interrupted_runs_leave_only_through_user_reconciliation() -> None:
    assert RUN_TRANSITIONS["interrupted"] == {"submitted", "not_submitted"}
    assert "interrupted" not in RUN_TERMINAL
    assert not any("interrupted" in targets for targets in RUN_TRANSITIONS.values())


def test_store_failure_after_the_click_fails_closed_and_restart_marks_unknown(tmp_path: Path, monkeypatch) -> None:
    s = m9.build(tmp_path, monkeypatch)
    try:
        done, view = m9.ready_attested(s)

        def broken(*args, **kwargs):
            raise m9.SubmissionStoreError("disk full")

        monkeypatch.setattr(s.repo, "finish_attempt", broken)
        result = s.subs.confirm(view.submission_id, m9.request_for(view))
        assert result.state == "submitted" and len(s.site.posts) == 1  # the portal confirmed; the row could not be written
        assert s.repo.get(view.submission_id).state == "submitting"  # stays claimed: never a second attempt
        assert s.repo.locking_record(application_key(URL)).submission_id == view.submission_id
        with pytest.raises((SubmissionStateError, m9.DuplicateSubmissionError)):
            s.subs.prepare(done.execution_id)
        restarted = SubmissionRepository(s.db)
        assert restarted.initialize() == 1
        assert restarted.get(view.submission_id).state == "submission_unknown"  # fail closed; the user reconciles
        assert len(s.site.posts) == 1
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


# ==========================================================================
# Access gates and unsupported-field handoffs not covered before
# ==========================================================================


def test_wizard_next_button_is_never_treated_as_a_submit_control(tmp_path: Path, monkeypatch) -> None:
    html = page(probe=False).replace('<button type="submit" id="submit_btn">Submit Application</button>',
                                     '<button type="submit" id="submit_btn">Next</button>')
    s = m9.build(tmp_path, monkeypatch, html)
    try:
        done = s.completed()  # page one of a wizard can still be filled and read back
        s.type_first_name()
        view = s.subs.prepare(done.execution_id)
        assert view.state == "blocked" and view.reasons == ["submit_control_name_unrecognized"]
        assert s.site.posts == [] and view.browser_open  # handed to the user; nothing clicked
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_iframe_fields_are_not_discovered_and_the_warning_reaches_the_final_review(tmp_path: Path, monkeypatch) -> None:
    extra = ('<iframe id="widget" title="Address widget" srcdoc="&lt;label for=a&gt;Street address&lt;/label&gt;'
             '&lt;input id=a name=street required&gt;"></iframe>')
    s = m9.build(tmp_path, monkeypatch, page(extra=extra, probe=False))
    try:
        report = FormDiscoveryService(session_factory=s.env.service._session_factory, scanner=m8.fast_scan).discover(URL)
        assert "iframes_not_inspected" in {issue.code for issue in report.issues}
        assert not any(field.label == "Street address" for field in report.fields)
        done = s.completed()
        s.type_first_name()
        view = s.subs.prepare(done.execution_id)
        assert view.state == "awaiting_final_confirmation"
        assert any("iframes_not_inspected" in warning for warning in view.preview.warnings)
        assert s.site.posts == []
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_custom_aria_control_stays_unsupported_from_discovery_to_fill(tmp_path: Path) -> None:
    extra = ('<label id="gh-label">GitHub Profile</label>'
             '<div id="gh" role="textbox" contenteditable="true" aria-labelledby="gh-label"></div>')
    env = make_env(tmp_path, page(extra=extra), profile_mutate=lambda d: d["online_profiles"].append(
        {"label": "GitHub", "url": "https://github.com/alex-example"}))
    try:
        github = next(f for f in env.report.fields if f.label == "GitHub Profile")
        assert github.discovery_status == "unsupported" and "custom_control" in {i.code for i in github.issues}
        review = env.review.view(env.review_id)
        assert next(f for f in review.fields if f.field_label == "GitHub Profile").review_status == "unsupported"
        done = env.confirm(env.start())
        assert done.state == "completed"
        assert env.run_js("() => document.getElementById('gh').textContent") == ""
        assert "https://github.com/alex-example" not in done.model_dump_json()
    finally:
        env.service.shutdown()


def test_invisible_recaptcha_is_a_warning_through_to_the_final_review(tmp_path: Path, monkeypatch) -> None:
    extra = '<div class="grecaptcha-badge" style="width:70px;height:60px"></div>'
    s = m9.build(tmp_path, monkeypatch, page(extra=extra, probe=False))
    try:
        assert "captcha_present_invisible" in {issue.code for issue in s.env.report.issues}
        done = s.completed()  # a warning never blocks filling
        s.type_first_name()
        view = s.subs.prepare(done.execution_id)
        assert view.state == "awaiting_final_confirmation"
        assert any("captcha_present_invisible" in warning for warning in view.preview.warnings)
        assert s.site.posts == []
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_duplicate_cancel_and_duplicate_user_report_are_idempotent(env: m8.Env, tmp_path: Path) -> None:
    done = env.confirm(env.start())
    first = env.service.cancel(done.execution_id)
    second = env.service.cancel(done.execution_id)
    assert first.state == second.state == "completed" and not second.browser_open
    assert first.summary == second.summary
    repo = TrackingRepository(tmp_path / "t.sqlite3")
    repo.initialize()
    tracking = ApplicationTrackingService(repo)
    now = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)
    run_id = tracking.execution_started(execution_id="e1", review_id="r", discovery_id="d", application_url=URL,
                                        page_title=m8.TITLE, at=now)
    tracking.execution_state("e1", "blocked", ["captcha_challenge"], now)
    tracking.report(run_id, UserReportRequest(status="reported_not_submitted", note="closed the window"))
    tracking.report(run_id, UserReportRequest(status="reported_not_submitted", note="closed the window"))
    detail = tracking.detail(run_id)
    assert detail.workflow_state == "blocked" and detail.user_report_status == "reported_not_submitted"
    assert [e.kind for e in detail.events] == ["transition", "transition", "user_report", "user_report"]
    for secret in SECRETS:
        assert secret not in detail.model_dump_json()


@pytest.fixture
def env(tmp_path: Path):
    environment = make_env(tmp_path)
    yield environment
    environment.service.shutdown()
