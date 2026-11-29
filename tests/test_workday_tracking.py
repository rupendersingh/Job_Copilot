"""M16 persistence, manual-report separation and synthetic browser integration."""

from datetime import timedelta
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.application_tracking.workday import WorkdayEvent
from app.application_tracking.repository import WorkdayTracking
from app.application_tracking.workday_routes import build_router
from app.form_discovery.browser_service import DiscoveryBrowserError, DiscoveryBrowserService
from app.form_discovery.service import DiscoveryInProgressError
from app.browser.browser_session import BrowserSession
from app.mapping_review.service import ReviewError
from test_workday_review import services, complete, change, URL, FIXTURES


@pytest.fixture
def tracked(services, tmp_path):
    browser, reviews, profile = services
    tracking = WorkdayTracking(tmp_path / "history.sqlite3")
    tracking.initialize()
    browser._tracking = tracking
    browser.run_id = tracking.start(URL + "?PRIVATE_QUERY=1#PRIVATE_FRAGMENT")
    return browser, reviews, tracking, browser.run_id


def test_recovery_is_atomic_and_idempotent_and_reports_are_independent(tmp_path):
    tracking = WorkdayTracking(tmp_path / "history.sqlite3")
    assert not tracking._path.exists()
    tracking.initialize()
    run_id = tracking.start(URL + "?PRIVATE_QUERY=1#PRIVATE_FRAGMENT")
    tracking.append(run_id, WorkdayEvent(state="fill_started", page_key="applyFlowMyInfoPage", review_id="review-1"))
    tracking.report(run_id, "reported_submitted")
    assert tracking.detail(run_id)[0]["state"] == "active"
    tracking.initialize()
    run, events = tracking.detail(run_id)
    assert run["state"] == "interrupted" and run["user_report"] == "reported_submitted"
    assert events[-2]["state"] == "fill_started" and events[-1]["state"] == "interrupted"
    tracking.initialize()
    assert tracking.detail(run_id)[1] == events
    with pytest.raises(ValueError):
        tracking.append(run_id, WorkdayEvent(state="fill_verified"))
    assert tracking.detail(run_id)[1] == events
    assert "PRIVATE_" not in str(tracking.history())


def test_multiple_page_reviews_and_revisit_remain_one_run(tracked):
    browser, reviews, tracking, run_id = tracked
    first, _ = complete(browser, reviews)
    assert browser.fill_review(reviews, first.review_id).status == "verified"
    change(browser, """() => {document.body.innerHTML =
      '<div data-automation-id="applyFlowPrimaryQuestionsPage"><label>Salary expectations<textarea></textarea></label></div>';}""")
    second = browser.start_review(reviews)
    # Revisit is a new review, never a replacement or reused approval.
    third = browser.start_review(reviews)
    run, events = tracking.detail(run_id)
    ready = [event for event in events if event["state"] == "review_ready"]
    assert [event["review_id"] for event in ready] == [first.review_id, second.review_id, third.review_id]
    assert ready[0]["page_key"] != ready[1]["page_key"]
    assert len(tracking.history()) == 1 and run["state"] == "active"
    fill = next(event for event in events if event["state"] == "fill_verified")
    assert fill["verified_count"] == 4
    assert "Alex" not in str(events) and "Salary" not in str(events)
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, first.review_id)
    assert len([e for e in tracking.detail(run_id)[1] if e["state"] == "fill_started"]) == 1


def test_event_insert_failure_rolls_back_session_transition(tmp_path):
    tracking = WorkdayTracking(tmp_path / "history.sqlite3")
    tracking.initialize()
    run_id = tracking.start(URL)
    before = tracking.detail(run_id)
    with sqlite3.connect(tracking._path) as db:
        db.execute("""CREATE TRIGGER fail_event BEFORE INSERT ON workday_page_events
                    BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        tracking.append(run_id, WorkdayEvent(state="closed"))
    assert tracking.detail(run_id) == before


def test_preserved_fields_are_not_recorded_as_verified_writes(tracked):
    browser, reviews, tracking, run_id = tracked
    view, _ = complete(browser, reviews)
    change(browser, "document.querySelector('[id=\"name--legalName--firstName\"]').value='Existing'")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "partial"
    event = tracking.detail(run_id)[1][-1]
    assert event["state"] == "fill_stopped" and event["verified_count"] == 3
    assert "Existing" not in str(tracking.detail(run_id))


def test_expired_review_records_refusal_without_write(tracked):
    browser, reviews, tracking, run_id = tracked
    view, artifact = complete(browser, reviews)
    reviews._clock = lambda: artifact.expires_at + timedelta(seconds=1)
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)
    events = tracking.detail(run_id)[1]
    assert events[-1]["state"] == "fill_refused"
    assert not any(e["state"] == "fill_started" for e in events)
    assert browser._worker.call(lambda _: browser._page.input_value('[id="name--legalName--firstName"]')) == ""


def test_window_close_releases_session_and_duplicate_close_is_harmless(tracked):
    browser, reviews, tracking, run_id = tracked
    complete(browser, reviews)
    browser._worker.call(lambda _: browser._page.close())
    with pytest.raises(DiscoveryBrowserError):
        browser.scan()
    run, events = tracking.detail(run_id)
    assert run["state"] == "session_lost" and events[-1]["state"] == "session_lost"
    browser.close()
    assert tracking.detail(run_id)[1] == events


def test_gate_is_reported_without_ending_run_and_busy_scan_does_not_mutate(tracked):
    browser, reviews, tracking, run_id = tracked
    change(browser, "document.body.innerHTML='<label>Password<input type=password value=PRIVATE_SECRET></label>'")
    assert browser.scan().report.discovery_status == "blocked"
    run, events = tracking.detail(run_id)
    assert run["state"] == "active" and events[-1]["state"] == "inspection_blocked"
    assert "PRIVATE_SECRET" not in str(events)
    browser._lock.acquire()
    try:
        with pytest.raises(DiscoveryInProgressError):
            browser.scan()
    finally:
        browser._lock.release()
    assert tracking.detail(run_id)[1] == events


def test_tracking_failure_does_not_make_fill_retryable(tracked, monkeypatch):
    browser, reviews, tracking, run_id = tracked
    view, _ = complete(browser, reviews)
    def broken(*args):
        raise sqlite3.OperationalError("PRIVATE_DATABASE_ERROR")
    monkeypatch.setattr(tracking, "append", broken)
    assert browser.fill_review(reviews, view.review_id).status == "verified"
    assert browser.tracking_error and "PRIVATE_" not in browser.tracking_error
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)


def test_uncertain_fill_consumes_review_and_never_records_success(tracked, monkeypatch):
    from app.form_discovery import browser_service
    browser, reviews, tracking, run_id = tracked
    view, _ = complete(browser, reviews)
    revision = browser._revision
    stopped_before_tracking = []
    original_append = tracking.append
    def observe(run_id, event):
        if event.state == "fill_uncertain":
            stopped_before_tracking.append(browser._revision != revision)
        original_append(run_id, event)
    monkeypatch.setattr(tracking, "append", observe)
    def broken(*args):
        raise RuntimeError("PRIVATE_PORTAL_ERROR")
    monkeypatch.setattr(browser_service, "fill_text_fields", broken)
    with pytest.raises(DiscoveryBrowserError, match="uncertain"):
        browser.fill_review(reviews, view.review_id)
    events = tracking.detail(run_id)[1]
    assert events[-1]["state"] == "fill_uncertain"
    assert stopped_before_tracking == [True]
    assert not any(e["state"] == "fill_verified" for e in events)
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)


def test_launch_anchors_posting_and_greenhouse_stays_untracked(tmp_path):
    tracking = WorkdayTracking(tmp_path / "history.sqlite3")
    tracking.initialize()
    class LocalSession(BrowserSession):
        def open_interactive_page(self, target):
            page = super().open_interactive_page("about:blank")
            page.route("https://**/*", lambda route: route.fulfill(
                body=(FIXTURES / "my-information.html").read_text(encoding="utf-8"), content_type="text/html"))
            page.goto(target)
            return page
    browser = DiscoveryBrowserService(LocalSession, tracking=tracking)
    try:
        browser.launch(URL)
        run_id = browser.run_id
        assert run_id and tracking.detail(run_id)[0]["application_url"] == URL
        with pytest.raises(DiscoveryBrowserError):
            browser.launch(URL)
        assert len(tracking.history()) == 1
        browser.close()
        assert tracking.detail(run_id)[0]["state"] == "closed"
        browser.launch("https://boards.greenhouse.io/example/jobs/1")
        assert browser.run_id is None and len(tracking.history()) == 1
    finally:
        browser.close()


def test_history_routes_report_validation_privacy_and_store_failure(tmp_path, monkeypatch):
    tracking = WorkdayTracking(tmp_path / "history.sqlite3")
    tracking.initialize()
    run_id = tracking.start(URL)
    tracking.append(run_id, WorkdayEvent(state="review_ready", page_key="applyFlowMyInfoPage", review_id="review-1"))
    app = FastAPI()
    app.include_router(build_router(lambda: tracking, lambda: None))
    with TestClient(app) as client:
        response = client.get("/workday-applications")
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        assert run_id in response.text
        response = client.get(f"/workday-applications/{run_id}")
        assert "review ready" in response.text and "not observed by JobCopilot" in response.text
        url = f"/workday-applications/{run_id}/report"
        assert client.post(url, data={"status": "reported_submitted"},
                           headers={"origin": "https://evil.test"}).status_code == 403
        assert client.post(url, data={"status": "PRIVATE_BAD_STATUS"}).status_code == 422
        assert client.post(url, content=b"\xff").status_code == 422
        assert client.post(url, data={"status": "reported_submitted"}).status_code == 200
        assert tracking.detail(run_id)[0]["state"] == "active"
        assert tracking.detail(run_id)[0]["user_report"] == "reported_submitted"
        assert client.get("/workday-applications/missing").status_code == 404
        def broken():
            raise sqlite3.OperationalError("PRIVATE_STORE_ERROR")
        monkeypatch.setattr(tracking, "history", broken)
        response = client.get("/workday-applications")
        assert response.status_code == 503 and "PRIVATE_STORE_ERROR" not in response.text
