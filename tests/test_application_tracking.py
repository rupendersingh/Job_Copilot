"""Milestone 10 tests: local application tracking.

Most tests drive the tracking service through the same hook methods the accepted
Milestone 8 and 9 services call, with no browser. A small number of integration
tests run a real synthetic fill and submission (real Chromium, synthetic pages,
local receiver; no external network, no real employer). Candidate data is synthetic.
"""

from __future__ import annotations

import ast
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app.main as main_module
import test_application_execution as m8
import test_application_submission as m9
from app.application_submission.models import SubmissionRecord
from app.application_submission.repository import SubmissionRepository, application_key
from app.application_submission.service import ApplicationSubmissionService
from app.application_tracking.models import (
    IN_FLIGHT_STATES,
    REVIEWABLE_OUTCOMES,
    RUN_STATES,
    TERMINAL_STATES,
    TRANSITIONS,
    RunRecord,
    UserReportRequest,
)
from app.application_tracking.repository import IllegalRunTransition, TrackingRepository, TrackingStoreError
from app.application_tracking.service import ApplicationTrackingService, RunNotFoundError
from app.job_intelligence.parser import JobParser
from app.job_intelligence.repository import JobRepository
from test_application_execution import GH, SECRETS, URL, make_env, page

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "app" / "application_tracking"
T0 = datetime(2026, 11, 11, 9, 0, 0, tzinfo=UTC)
TITLE = "Job Application for QA Engineer at Example Co"
HTML = {"accept": "text/html"}


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def tick(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now

    def __call__(self) -> datetime:
        return self.now


class Harness:
    """Tracking service plus a real Milestone 9 repository on a temporary file, driven through the hooks."""

    def __init__(self, tmp_path: Path, *, jobs: JobRepository | None = None, browser_open: bool = False) -> None:
        self.db = tmp_path / "tracking.sqlite3"
        self.repo = TrackingRepository(self.db)
        self.repo.initialize()
        self.subs = SubmissionRepository(tmp_path / "submissions.sqlite3")
        self.subs.initialize()
        self.clock = Clock()
        self.open_executions: set[str] = set()
        self.service = ApplicationTrackingService(
            self.repo, submissions=self.subs, clock=self.clock,
            job_lookup=(lambda url: jobs.find_by_application_url(url)) if jobs else None,
            browser_probe=lambda execution_id: execution_id in self.open_executions)
        self.counter = 0

    def start(self, execution_id: str | None = None, url: str = URL + "?gh_src=abc", title: str | None = TITLE) -> str:
        self.counter += 1
        execution_id = execution_id or f"execution_{self.counter:04d}"
        run_id = self.service.execution_started(
            execution_id=execution_id, review_id="review_1", discovery_id="discovery_1", application_url=url,
            page_title=title, at=self.clock.tick())
        assert run_id is not None
        return execution_id

    def exec_state(self, execution_id: str, state: str, reasons: list[str] | None = None) -> None:
        self.service.execution_state(execution_id, state, reasons or [], self.clock.tick())

    def filled(self, execution_id: str | None = None) -> str:
        execution_id = self.start(execution_id)
        for state in ("page_verification", "preview_pending", "awaiting_execution_confirmation", "filling",
                      "verification", "completed"):
            self.exec_state(execution_id, state)
        return execution_id

    def submission_row(self, execution_id: str, submission_id: str, state: str = "awaiting_final_confirmation") -> None:
        now = self.clock.now
        self.subs.insert(SubmissionRecord(
            submission_id=submission_id, execution_id=execution_id, review_id="review_1",
            application_key=application_key(URL), application_url=URL, company="Example Co", job_title="QA Engineer",
            state="preparing", created_at=now, updated_at=now))
        if state != "preparing":
            self.subs.update_state(submission_id, state, now)

    def sub_state(self, execution_id: str, submission_id: str, state: str, reasons: list[str] | None = None) -> None:
        self.service.submission_state(execution_id, submission_id, state, reasons or [], self.clock.tick())

    def run_for(self, execution_id: str) -> RunRecord:
        record = self.repo.get_by_execution(execution_id)
        assert record is not None
        return record


@pytest.fixture
def h(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


@pytest.fixture
def client(h: Harness, monkeypatch) -> TestClient:
    monkeypatch.setattr(main_module, "application_tracking_service", h.service)
    return TestClient(main_module.app)


def db_dump(path: Path) -> str:
    with sqlite3.connect(path) as connection:
        rows = connection.execute("SELECT * FROM application_runs").fetchall()
        rows += connection.execute("SELECT * FROM application_run_events").fetchall()
    return repr(rows)


# ==========================================================================
# Persistence
# ==========================================================================


def test_create_and_retrieve_an_application_run(h: Harness) -> None:
    execution_id = h.start()
    run = h.run_for(execution_id)
    assert run.run_id.startswith("run_") and run.workflow_state == "approved"
    assert (run.company, run.job_title) == ("Example Co", "QA Engineer")
    assert run.application_url == URL and "gh_src" not in run.application_url  # query string never stored
    assert run.application_key == application_key(URL)
    assert (run.review_id, run.discovery_id, run.execution_id) == ("review_1", "discovery_1", execution_id)
    assert run.submission_id is None and run.job_id is None and run.previous_run_id is None
    assert run.user_report_status == "not_reported" and run.user_reported_at is None
    assert h.repo.get(run.run_id) == run
    events = h.repo.events(run.run_id)
    assert [(e.sequence, e.kind, e.from_state, e.to_state, e.reason) for e in events] == [
        (1, "transition", None, "approved", "approval_verified")]


def test_state_transitions_persist_in_order_with_timestamps_and_reasons(h: Harness) -> None:
    execution_id = h.filled()
    run = h.run_for(execution_id)
    assert run.workflow_state == "filled" and run.last_reason == "all_attempted_verified"
    events = h.repo.events(run.run_id)
    assert [e.to_state for e in events] == [
        "approved", "page_verification", "awaiting_fill_confirmation", "filling", "verification", "filled"]
    assert [e.sequence for e in events] == list(range(1, 7))
    assert all(a.occurred_at < b.occurred_at for a, b in zip(events, events[1:]))
    assert run.updated_at == events[-1].occurred_at and run.created_at == events[0].occurred_at
    assert all(e.reference == execution_id for e in events)


def test_history_is_available_after_repository_reinitialization(h: Harness) -> None:
    first = h.filled()
    second = h.start()
    h.exec_state(second, "page_verification")
    h.exec_state(second, "blocked", ["captcha_challenge"])
    reopened = TrackingRepository(h.db)
    assert reopened.initialize() == 0  # idempotent; nothing in flight to recover
    assert reopened.initialize() == 0
    runs = {r.execution_id: r for r in reopened.list_runs()}
    assert runs[first].workflow_state == "filled" and runs[second].workflow_state == "blocked"
    assert runs[second].last_reason == "captcha_challenge"
    assert len(reopened.events(runs[first].run_id)) == 6
    service = ApplicationTrackingService(reopened, submissions=h.subs)
    assert {r.workflow_state for r in service.history().runs} == {"filled", "blocked"}


def test_foreign_keys_and_invalid_references_are_refused(h: Harness) -> None:
    execution_id = h.start()
    run = h.run_for(execution_id)
    now = T0.isoformat()
    with sqlite3.connect(h.db) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):  # an event needs an existing run
            connection.execute(
                "INSERT INTO application_run_events (run_id, sequence, kind, to_state, occurred_at) VALUES (?,?,?,?,?)",
                ("run_missing", 1, "transition", "filled", now))
        with pytest.raises(sqlite3.IntegrityError):  # the workflow state is constrained
            connection.execute("UPDATE application_runs SET workflow_state='submitted_by_magic' WHERE run_id=?", (run.run_id,))
        with pytest.raises(sqlite3.IntegrityError):  # and so is the report status
            connection.execute("UPDATE application_runs SET user_report_status='maybe' WHERE run_id=?", (run.run_id,))
    with pytest.raises(TrackingStoreError):
        h.repo.transition("run_missing", "page_verification", None, h.clock.tick())
    with pytest.raises(TrackingStoreError):
        h.repo.transition(run.run_id, "not_a_state", None, h.clock.tick())
    with pytest.raises(TrackingStoreError):
        h.repo.record_user_report("run_missing", "reported_submitted", "", h.clock.tick())
    with pytest.raises(TrackingStoreError):
        h.repo.record_user_report(run.run_id, "maybe", "", h.clock.tick())
    with pytest.raises(TrackingStoreError):  # a run must be born in 'approved'
        h.repo.insert_run(run.model_copy(update={"run_id": "run_x", "execution_id": "execution_x", "workflow_state": "filled"}))
    assert h.repo.get(run.run_id) == run and len(h.repo.events(run.run_id)) == 1


def test_duplicate_runs_and_concurrent_changes_are_refused(h: Harness) -> None:
    execution_id = h.start()
    run = h.run_for(execution_id)
    with pytest.raises(TrackingStoreError):  # one run per execution
        h.repo.insert_run(run.model_copy(update={"run_id": "run_other"}))
    with pytest.raises(TrackingStoreError):  # run ids are unique
        h.repo.insert_run(run.model_copy(update={"execution_id": "execution_other"}))
    assert len(h.repo.list_runs()) == 1
    # The hook reports the duplicate as a tracking error instead of raising into the workflow.
    assert h.service.execution_started(execution_id=execution_id, review_id="r", discovery_id="d",
                                       application_url=URL, page_title=TITLE, at=h.clock.tick()) is None
    assert h.service.last_error and "run start" in h.service.last_error


def test_a_transition_is_atomic_and_rolls_back_on_failure(h: Harness, monkeypatch) -> None:
    execution_id = h.start()
    run = h.run_for(execution_id)

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("simulated failure after the run row was updated")

    monkeypatch.setattr(h.repo, "_insert_event", broken)
    with pytest.raises(sqlite3.OperationalError):
        h.repo.transition(run.run_id, "page_verification", None, h.clock.tick())
    monkeypatch.undo()
    again = h.repo.get(run.run_id)
    assert again.workflow_state == "approved" and again.updated_at == run.updated_at  # the UPDATE was rolled back
    assert len(h.repo.events(run.run_id)) == 1
    h.repo.transition(run.run_id, "page_verification", None, h.clock.tick())  # and the record still works
    assert h.repo.get(run.run_id).workflow_state == "page_verification"


def test_initialization_is_idempotent_and_never_happens_at_import(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "nested" / "tracking.sqlite3"
    repo = TrackingRepository(path)
    assert not path.exists() and not path.parent.exists()  # constructing does nothing
    assert repo.initialize() == 0 and repo.initialize() == 0
    with sqlite3.connect(path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"application_runs", "application_run_events"} <= tables
    # The real application creates the tracking schema only when it starts (lifespan), not when it is imported.
    fresh = TrackingRepository(tmp_path / "app" / "jobcopilot.sqlite3")
    monkeypatch.setattr(main_module, "tracking_repository", fresh)
    monkeypatch.setattr(main_module, "submission_repository", SubmissionRepository(tmp_path / "app" / "jobcopilot.sqlite3"))
    assert not (tmp_path / "app").exists()
    with TestClient(main_module.app):
        assert (tmp_path / "app" / "jobcopilot.sqlite3").exists()
        with sqlite3.connect(tmp_path / "app" / "jobcopilot.sqlite3") as connection:
            names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"application_runs", "application_run_events", "application_submissions"} <= names


def test_restart_recovery_marks_in_flight_runs_interrupted_and_leaves_the_rest(h: Harness) -> None:
    resting = h.filled()
    mid_fill = h.start()
    h.exec_state(mid_fill, "page_verification")
    h.exec_state(mid_fill, "awaiting_execution_confirmation")
    h.exec_state(mid_fill, "filling")
    in_review = h.filled()
    h.submission_row(in_review, "submission_review_1")
    h.service.submission_started(in_review, "submission_review_1", h.clock.tick())
    h.sub_state(in_review, "submission_review_1", "awaiting_final_confirmation")
    failed = h.start()
    h.exec_state(failed, "page_verification")
    h.exec_state(failed, "failed", ["browser_error"])

    restarted = TrackingRepository(h.db)
    assert restarted.initialize() == 2  # the mid-fill run and the run in final review
    by_exec = {r.execution_id: r for r in restarted.list_runs()}
    assert by_exec[mid_fill].workflow_state == "interrupted" and by_exec[mid_fill].last_reason == "process_restart"
    assert by_exec[in_review].workflow_state == "interrupted"
    assert by_exec[in_review].submission_id == "submission_review_1"  # the reference is kept
    assert by_exec[resting].workflow_state == "filled"  # a completed fill is a last known state, not interrupted
    assert by_exec[failed].workflow_state == "failed" and by_exec[failed].last_reason == "browser_error"
    assert restarted.events(by_exec[mid_fill].run_id)[-1].to_state == "interrupted"
    # Tracking recovery never writes the Milestone 9 table: the submission row is exactly as Milestone 9 left it.
    assert h.subs.get("submission_review_1").state == "awaiting_final_confirmation"
    assert restarted.initialize() == 0


def test_state_machine_is_explicit_and_fails_closed() -> None:
    assert set(TRANSITIONS) == set(RUN_STATES)
    for state in TERMINAL_STATES:
        assert TRANSITIONS[state] == frozenset(), state
    assert TRANSITIONS["submission_unknown"] == {"submitted", "not_submitted"}
    assert not any("interrupted" in targets for targets in TRANSITIONS.values())  # only restart recovery
    assert not any("approved" in targets for targets in TRANSITIONS.values())  # only at run start
    assert "submission_confirmed" not in TRANSITIONS["submission_review"]  # the final review must be shown first
    assert TRANSITIONS["filled"] == {"submission_review"}
    assert IN_FLIGHT_STATES.isdisjoint(TERMINAL_STATES)
    assert {"blocked", "failed", "cancelled", "interrupted", "submission_unknown"} <= REVIEWABLE_OUTCOMES


def test_illegal_transitions_are_refused_and_recorded_not_applied(h: Harness) -> None:
    execution_id = h.filled()
    run = h.run_for(execution_id)
    with pytest.raises(IllegalRunTransition):
        h.repo.transition(run.run_id, "submitted", None, h.clock.tick())  # filled cannot jump to submitted
    with pytest.raises(IllegalRunTransition):
        h.repo.transition(run.run_id, "filling", None, h.clock.tick())  # and never goes backwards
    assert h.repo.get(run.run_id).workflow_state == "filled" and len(h.repo.events(run.run_id)) == 6
    h.service.submission_state(execution_id, "submission_x", "submitted", [], h.clock.tick())  # through the hook
    assert h.repo.get(run.run_id).workflow_state == "filled"
    assert h.service.last_error and "submitted" in h.service.last_error


# ==========================================================================
# The journey through the hooks (no browser)
# ==========================================================================


def test_full_journey_from_approval_to_submitted_is_recorded_with_references(h: Harness) -> None:
    execution_id = h.filled()
    h.submission_row(execution_id, "submission_1")
    h.service.submission_started(execution_id, "submission_1", h.clock.tick())
    h.sub_state(execution_id, "submission_1", "ready_for_submission")  # internal sub-step: no event
    h.sub_state(execution_id, "submission_1", "awaiting_final_confirmation")
    h.sub_state(execution_id, "submission_1", "submitting")
    h.subs.claim_attempt("submission_1", h.clock.now, 1)
    h.subs.finish_attempt("submission_1", "submitted", h.clock.now, evidence_type="confirmation_text",
                          evidence_ref=f"https://{GH}/example/jobs/1#thank_you_for_applying")
    h.sub_state(execution_id, "submission_1", "submitted")
    run = h.run_for(execution_id)
    assert run.workflow_state == "submitted" and run.submission_id == "submission_1"
    assert run.last_reason == "portal_evidence"
    events = h.repo.events(run.run_id)
    assert [e.to_state for e in events[6:]] == [
        "submission_review", "awaiting_final_confirmation", "submission_confirmed", "submitted"]
    assert all(e.reference == "submission_1" for e in events[6:])
    detail = h.service.detail(run.run_id)
    assert detail.technical_submission is not None and detail.technical_submission.state == "submitted"
    assert detail.technical_submission.known and detail.technical_submission.evidence_type == "confirmation_text"
    assert detail.terminal and not detail.browser_open and detail.user_report_status == "not_reported"


def test_blocked_failed_cancelled_and_incomplete_runs_carry_safe_reason_codes(h: Harness) -> None:
    blocked = h.start()
    h.exec_state(blocked, "page_verification")
    h.exec_state(blocked, "blocked", ["captcha_challenge", "login_required"])
    failed = h.start()
    h.exec_state(failed, "page_verification")
    h.exec_state(failed, "failed", ["browser_error"])
    cancelled = h.start()
    h.exec_state(cancelled, "page_verification")
    h.exec_state(cancelled, "awaiting_execution_confirmation")
    h.exec_state(cancelled, "cancelled")  # the user cancelled: the workflow gives no code
    partial = h.start()
    for state in ("page_verification", "awaiting_execution_confirmation", "filling"):
        h.exec_state(partial, state)
    h.exec_state(partial, "partial")
    sub_blocked = h.filled()
    h.submission_row(sub_blocked, "submission_b")
    h.service.submission_started(sub_blocked, "submission_b", h.clock.tick())
    h.sub_state(sub_blocked, "submission_b", "blocked", ["submit_control_missing"])
    expected = {blocked: ("blocked", "captcha_challenge,login_required"), failed: ("failed", "browser_error"),
                cancelled: ("cancelled", "user_cancelled"), partial: ("partially_filled", "fill_incomplete"),
                sub_blocked: ("submission_blocked", "submit_control_missing")}
    for execution_id, (state, reason) in expected.items():
        run = h.run_for(execution_id)
        assert (run.workflow_state, run.last_reason) == (state, reason), execution_id
        summary = next(r for r in h.service.history().runs if r.run_id == run.run_id)
        assert summary.reviewable_outcome
    # A blocked submission keeps the window open: the user handles it and a new review is prepared from the same run.
    h.submission_row(sub_blocked, "submission_c")
    h.service.submission_started(sub_blocked, "submission_c", h.clock.tick())
    run = h.run_for(sub_blocked)
    assert run.workflow_state == "submission_review" and run.submission_id == "submission_c"
    assert [e.reference for e in h.repo.events(run.run_id)][-3:] == ["submission_b", "submission_b", "submission_c"]


def test_superseded_review_and_restart_recovered_submission_are_represented(h: Harness) -> None:
    execution_id = h.filled()
    h.submission_row(execution_id, "submission_old")
    h.service.submission_started(execution_id, "submission_old", h.clock.tick())
    h.sub_state(execution_id, "submission_old", "awaiting_final_confirmation")
    h.sub_state(execution_id, "submission_old", "cancelled", ["superseded"])  # a new preparation supersedes it
    h.submission_row(execution_id, "submission_new")
    h.service.submission_started(execution_id, "submission_new", h.clock.tick())
    run = h.run_for(execution_id)
    assert run.workflow_state == "submission_review" and run.submission_id == "submission_new"
    states = [e.to_state for e in h.repo.events(run.run_id)]
    assert states[-4:] == ["submission_review", "awaiting_final_confirmation", "submission_cancelled", "submission_review"]


def test_hooks_never_raise_into_the_workflow_and_failures_are_visible(tmp_path: Path) -> None:
    broken_path = tmp_path / "not_a_db"
    broken_path.mkdir()  # a directory cannot be opened as a database
    repo = TrackingRepository(broken_path)
    service = ApplicationTrackingService(repo)
    assert service.execution_started(execution_id="execution_x", review_id="r", discovery_id="d", application_url=URL,
                                     page_title=TITLE, at=T0) is None
    service.execution_state("execution_x", "page_verification", [], T0)
    service.submission_started("execution_x", "submission_x", T0)
    service.submission_state("execution_x", "submission_x", "submitted", [], T0)
    assert service.last_error is not None and "execution_x" in service.last_error
    with pytest.raises(Exception):  # the user-facing history still reports the real problem instead of hiding it
        service.history()
    # A healthy store with an unknown execution: the hook records the problem and returns.
    healthy = Harness(tmp_path / "healthy")
    healthy.service.execution_state("execution_unknown", "filling", [], T0)
    assert healthy.service.last_error and "No run is recorded" in healthy.service.last_error
    assert healthy.service.history().tracking_error == healthy.service.last_error


def test_runs_link_to_a_single_matching_job_record_and_to_the_previous_run(tmp_path: Path) -> None:
    jobs = JobRepository(tmp_path / "jobs.sqlite3")
    harness = Harness(tmp_path, jobs=jobs)
    first = harness.start()
    assert harness.run_for(first).job_id is None  # no job record: nothing is linked
    job = jobs.save(JobParser().extract(URL + "?gh_src=xyz", m8.page()))
    second = harness.start()
    run2 = harness.run_for(second)
    assert run2.job_id == job.job_id  # exactly one record with the same host and path
    assert run2.previous_run_id == harness.run_for(first).run_id
    jobs.save(JobParser().extract(URL, m8.page()))  # a second matching record makes the link ambiguous
    third = harness.start()
    assert harness.run_for(third).job_id is None and harness.run_for(third).previous_run_id == run2.run_id
    other = harness.start(url=f"https://{GH}/other/jobs/2")
    assert harness.run_for(other).previous_run_id is None
    untitled = harness.start(title="Untitled page")  # no "Job Application for X at Y" title: nothing is guessed
    assert harness.run_for(untitled).company is None and harness.run_for(untitled).job_title is None


# ==========================================================================
# User-reported outcomes
# ==========================================================================


def test_record_submitted_and_not_submitted_reports_with_time_and_note(h: Harness) -> None:
    execution_id = h.filled()
    run = h.run_for(execution_id)
    h.clock.tick()
    detail = h.service.report(run.run_id, UserReportRequest(status="reported_submitted", note="Clicked submit myself."))
    assert detail.user_report_status == "reported_submitted" and detail.user_reported_at == h.clock.now
    assert detail.user_report_note == "Clicked submit myself."
    h.clock.tick()
    detail = h.service.report(run.run_id, UserReportRequest(status="reported_not_submitted"))
    assert detail.user_report_status == "reported_not_submitted" and detail.user_report_note is None
    assert detail.user_reported_at == h.clock.now
    reports = [e for e in detail.events if e.kind == "user_report"]
    assert [(e.reason, e.note) for e in reports] == [("reported_submitted", "Clicked submit myself."),
                                                     ("reported_not_submitted", None)]
    assert all(e.to_state is None and e.from_state is None for e in reports)
    cleared = h.service.report(run.run_id, UserReportRequest(status="not_reported"))
    assert cleared.user_report_status == "not_reported"
    with pytest.raises(RunNotFoundError):
        h.service.report("run_missing", UserReportRequest(status="reported_submitted"))


def test_invalid_report_statuses_and_notes_are_rejected(h: Harness, client: TestClient) -> None:
    execution_id = h.filled()
    run = h.run_for(execution_id)
    for bad in ({"status": "submitted"}, {"status": "yes"}, {"status": "reported_submitted", "note": "x" * 501},
                {"status": "reported_submitted", "note": "bad\x00byte"}, {"status": "reported_submitted", "extra": 1}):
        with pytest.raises(ValidationError):
            UserReportRequest.model_validate(bad)
    assert client.post(f"/applications/{run.run_id}/report", json={"status": "submitted"}).status_code == 422
    assert client.post(f"/applications/{run.run_id}/report", json={"status": "reported_submitted", "note": "x" * 501}
                       ).status_code == 422
    form = client.post(f"/applications/{run.run_id}/report", data={"status": "maybe"}, headers=HTML)
    assert form.status_code == 422 and "invalid" in form.text
    assert client.post(f"/applications/{run.run_id}/report", content="{bad", headers={"content-type": "application/json"}
                       ).status_code == 422
    assert client.post(f"/applications/{run.run_id}/report", json={"status": "reported_submitted"},
                       headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/applications/run_missing/report", json={"status": "reported_submitted"}).status_code == 404
    assert h.run_for(execution_id).user_report_status == "not_reported"


def test_a_user_report_never_changes_technical_state(h: Harness) -> None:
    execution_id = h.filled()
    h.submission_row(execution_id, "submission_u")
    h.service.submission_started(execution_id, "submission_u", h.clock.tick())
    h.sub_state(execution_id, "submission_u", "awaiting_final_confirmation")
    h.sub_state(execution_id, "submission_u", "submitting")
    h.subs.claim_attempt("submission_u", h.clock.now, 0)
    h.subs.finish_attempt("submission_u", "submission_unknown", h.clock.now, reason="no_confirmation_evidence")
    h.sub_state(execution_id, "submission_u", "submission_unknown", ["no_confirmation_evidence"])
    run_before = h.run_for(execution_id)
    submission_before = h.subs.get("submission_u")
    before_dump = m9.db_dump(h.subs._path)

    detail = h.service.report(run_before.run_id, UserReportRequest(status="reported_submitted", note="Saw the thank-you page."))

    run_after = h.run_for(execution_id)
    assert run_after.workflow_state == "submission_unknown" == run_before.workflow_state
    assert run_after.last_reason == run_before.last_reason and run_after.updated_at == run_before.updated_at
    assert run_after.submission_id == "submission_u"
    assert h.subs.get("submission_u") == submission_before and m9.db_dump(h.subs._path) == before_dump
    assert detail.technical_submission is not None and not detail.technical_submission.known
    assert detail.technical_submission.state == "submission_unknown"
    assert detail.user_report_status == "reported_submitted"  # separate, side by side
    assert [e.kind for e in detail.events][-2:] == ["transition", "user_report"]


def test_technical_updates_never_overwrite_a_user_report(h: Harness) -> None:
    execution_id = h.start()
    run = h.run_for(execution_id)
    h.service.report(run.run_id, UserReportRequest(status="reported_not_submitted", note="Changed my mind."))
    reported_at = h.run_for(execution_id).user_reported_at
    for state in ("page_verification", "awaiting_execution_confirmation", "filling", "verification", "completed"):
        h.exec_state(execution_id, state)
    h.submission_row(execution_id, "submission_t")
    h.service.submission_started(execution_id, "submission_t", h.clock.tick())
    h.sub_state(execution_id, "submission_t", "blocked", ["password_field"])
    run = h.run_for(execution_id)
    assert run.workflow_state == "submission_blocked"
    assert (run.user_report_status, run.user_report_note, run.user_reported_at) == (
        "reported_not_submitted", "Changed my mind.", reported_at)
    restarted = TrackingRepository(h.db)
    restarted.initialize()
    again = restarted.get(run.run_id)
    assert (again.user_report_status, again.user_report_note) == ("reported_not_submitted", "Changed my mind.")


def test_submission_unknown_stays_unknown_until_milestone_9_reconciliation(h: Harness) -> None:
    execution_id = h.filled()
    h.submission_row(execution_id, "submission_k")
    h.service.submission_started(execution_id, "submission_k", h.clock.tick())
    h.sub_state(execution_id, "submission_k", "awaiting_final_confirmation")
    h.sub_state(execution_id, "submission_k", "submitting")
    h.subs.claim_attempt("submission_k", h.clock.now, 0)
    h.subs.finish_attempt("submission_k", "submission_unknown", h.clock.now, reason="no_confirmation_evidence")
    h.sub_state(execution_id, "submission_k", "submission_unknown", ["no_confirmation_evidence"])
    run = h.run_for(execution_id)
    h.service.report(run.run_id, UserReportRequest(status="reported_submitted"))  # the user's word alone
    summary = next(r for r in h.service.history().runs if r.run_id == run.run_id)
    assert summary.workflow_state == "submission_unknown"
    assert summary.technical_submission is not None and not summary.technical_submission.known
    assert summary.user_report_status == "reported_submitted"
    # Only the Milestone 9 mechanism changes the technical record; tracking then follows it.
    h.subs.reconcile("submission_k", "submitted", h.clock.tick())
    h.sub_state(execution_id, "submission_k", "submitted", ["user_reconciled"])
    summary = next(r for r in h.service.history().runs if r.run_id == run.run_id)
    assert summary.workflow_state == "submitted" and summary.last_reason == "user_reconciled"
    assert summary.technical_submission.state == "submitted"
    assert summary.technical_submission.evidence_type == "user_reconciled"  # labelled as the user's report, not portal proof
    assert summary.technical_submission.known


# ==========================================================================
# History UI
# ==========================================================================


def test_history_page_lists_runs_with_technical_state_and_user_report_separately(h: Harness, client: TestClient) -> None:
    first = h.filled()
    h.submission_row(first, "submission_h1")
    h.service.submission_started(first, "submission_h1", h.clock.tick())
    h.sub_state(first, "submission_h1", "awaiting_final_confirmation")
    h.sub_state(first, "submission_h1", "submitting")
    h.subs.claim_attempt("submission_h1", h.clock.now, 0)
    h.subs.finish_attempt("submission_h1", "submitted", h.clock.now, evidence_type="confirmation_url",
                          evidence_ref=f"https://{GH}/example/jobs/1/confirmation")
    h.sub_state(first, "submission_h1", "submitted")
    second = h.start(url=f"https://{GH}/other/jobs/2", title="Job Application for Data Analyst at Other Co")
    h.exec_state(second, "page_verification")
    h.exec_state(second, "blocked", ["captcha_challenge"])
    h.service.report(h.run_for(second).run_id, UserReportRequest(status="reported_not_submitted", note="CAPTCHA."))

    response = client.get("/applications", headers=HTML)
    assert response.status_code == 200
    text = response.text
    assert text.count('class="run-row"') == 2
    for expected in ("Example Co", "QA Engineer", "Other Co", "Data Analyst", f"{GH}/example/jobs/1",
                     "Technical submission state", "Your report", "no submission attempt", "captcha_challenge",
                     "reported not submitted", "not reported", "submitted", "Open record"):
        assert expected in text, expected
    assert "history-empty" not in text and "untracked-table" not in text and "tracking-error" not in text
    rows = text.split('class="run-row"')[1:]
    assert rows[0].index("Other Co") >= 0  # most recently updated first
    blocked_row = next(r for r in rows if "Other Co" in r)
    assert "blocked" in blocked_row and "(review)" in blocked_row and "reported not submitted" in blocked_row
    submitted_row = next(r for r in rows if "Example Co" in r)
    assert 'class="technical"' in submitted_row and "status-submitted" in submitted_row and "not reported" in submitted_row

    data = client.get("/applications").json()
    assert [r["workflow_state"] for r in data["runs"]] == ["blocked", "submitted"]
    assert data["runs"][1]["technical_submission"]["state"] == "submitted"
    assert data["runs"][1]["user_report_status"] == "not_reported"
    assert data["runs"][0]["technical_submission"] is None and data["runs"][0]["user_report_status"] == "reported_not_submitted"
    assert data["untracked_submissions"] == [] and data["tracking_error"] is None


def test_detail_page_shows_timeline_technical_state_and_report_form(h: Harness, client: TestClient) -> None:
    execution_id = h.filled()
    h.open_executions.add(execution_id)
    run = h.run_for(execution_id)
    response = client.get(f"/applications/{run.run_id}", headers=HTML)
    assert response.status_code == 200
    text = response.text
    for expected in ("QA Engineer", "Example Co", "Technical state", "Your report", "Timeline", 'id="report-form"',
                     "approved", "page verification", "awaiting fill confirmation", "filling", "verification",
                     "<strong>filled</strong>", "all_attempted_verified", "no submission attempt",
                     "still open in this process", run.review_id, run.execution_id, "not reported"):
        assert expected in text, expected
    assert text.count('class="event event-transition"') == 6
    saved = client.post(f"/applications/{run.run_id}/report", follow_redirects=False,
                        data={"status": "reported_submitted", "note": "Submitted in the open window."})
    assert saved.status_code == 303 and saved.headers["location"] == f"/applications/{run.run_id}"
    after = client.get(f"/applications/{run.run_id}", headers=HTML).text
    assert "reported submitted" in after and "Submitted in the open window." in after
    assert after.count('class="event event-user_report"') == 1
    assert 'id="workflow-state">filled' in after  # unchanged by the report
    detail = client.get(f"/applications/{run.run_id}").json()
    assert detail["workflow_state"] == "filled" and detail["user_report_status"] == "reported_submitted"
    assert detail["browser_open"] is True and len(detail["events"]) == 7
    h.open_executions.clear()
    assert client.get(f"/applications/{run.run_id}").json()["browser_open"] is False


def test_failed_blocked_cancelled_and_interrupted_records_can_be_opened(h: Harness, client: TestClient) -> None:
    outcomes = {}
    for state, reasons in (("blocked", ["otp_field"]), ("failed", ["browser_error"]), ("cancelled", [])):
        execution_id = h.start()
        h.exec_state(execution_id, "page_verification")
        h.exec_state(execution_id, state, reasons)
        outcomes[state] = h.run_for(execution_id)
    interrupted = h.start()
    h.exec_state(interrupted, "page_verification")
    h.exec_state(interrupted, "awaiting_execution_confirmation")
    TrackingRepository(h.db).initialize()  # a restart
    outcomes["interrupted"] = h.run_for(interrupted)
    unknown = h.filled()
    h.submission_row(unknown, "submission_q")
    h.service.submission_started(unknown, "submission_q", h.clock.tick())
    h.sub_state(unknown, "submission_q", "awaiting_final_confirmation")
    h.sub_state(unknown, "submission_q", "submitting")
    h.subs.claim_attempt("submission_q", h.clock.now, 0)
    h.subs.finish_attempt("submission_q", "submission_unknown", h.clock.now, reason="click_error_or_timeout")
    h.sub_state(unknown, "submission_q", "submission_unknown", ["click_error_or_timeout"])
    outcomes["submission_unknown"] = h.run_for(unknown)

    listing = client.get("/applications", headers=HTML).text
    expectations = {"blocked": ("otp_field", "no submission attempt"), "failed": ("browser_error", "no submission attempt"),
                    "cancelled": ("user_cancelled", "no submission attempt"),
                    "interrupted": ("process_restart", "no submission attempt"),
                    "submission_unknown": ("click_error_or_timeout", "outcome unknown")}
    for state, run in outcomes.items():
        reason, technical = expectations[state]
        assert run.workflow_state == state
        row = listing.split(f'data-run-id="{run.run_id}"')[1].split("</tr>")[0]
        assert reason in row and technical in row and "(review)" in row, state
        detail = client.get(f"/applications/{run.run_id}", headers=HTML)
        assert detail.status_code == 200
        assert f'id="last-reason">{reason}' in detail.text
        if state != "submission_unknown":
            assert "(final for this run)" in detail.text
        assert "no browser window for this run is open" in detail.text
        assert 'id="user-report-status">not reported' in detail.text
    unknown_detail = client.get(f"/applications/{outcomes['submission_unknown'].run_id}", headers=HTML).text
    assert "outcome unknown" in unknown_detail and "reconcile it in the submission screen" in unknown_detail
    assert "(final for this run)" not in unknown_detail  # reconciliation can still move it


def test_empty_and_unavailable_states_are_explained(h: Harness, client: TestClient) -> None:
    empty = client.get("/applications", headers=HTML)
    assert empty.status_code == 200 and 'id="history-empty"' in empty.text and "history-table" not in empty.text
    assert client.get("/applications").json() == {"runs": [], "untracked_submissions": [], "tracking_error": None}
    missing = client.get("/applications/run_missing", headers=HTML)
    assert missing.status_code == 404 and "not found" in missing.text and "Back to the application history" in missing.text
    assert client.get("/applications/run_missing").status_code == 404
    # A run that references a submission whose row cannot be read says so instead of guessing.
    execution_id = h.filled()
    h.service.submission_started(execution_id, "submission_gone", h.clock.tick())
    run = h.run_for(execution_id)
    detail = client.get(f"/applications/{run.run_id}", headers=HTML).text
    assert "record cannot be read" in detail and "submission_gone" in detail
    listing = client.get("/applications", headers=HTML).text
    assert "submission record unavailable" in listing
    summary = client.get("/applications").json()["runs"][0]
    assert summary["submission_record_missing"] is True and summary["technical_submission"] is None
    # A Milestone 9 row without a run is listed as stored, never turned into a run.
    h.submission_row("execution_untracked", "submission_untracked", "blocked")
    listing = client.get("/applications", headers=HTML).text
    assert 'id="untracked-table"' in listing and "submission_untracked" in listing and "nothing was reconstructed" in listing
    assert len(client.get("/applications").json()["runs"]) == 1


def test_no_candidate_values_or_sensitive_data_are_stored_or_shown(h: Harness, client: TestClient) -> None:
    execution_id = h.filled()
    run = h.run_for(execution_id)
    h.service.report(run.run_id, UserReportRequest(status="reported_submitted", note="Done."))
    dump = db_dump(h.db)
    pages = client.get("/applications", headers=HTML).text + client.get(f"/applications/{run.run_id}", headers=HTML).text
    pages += client.get("/applications").text + client.get(f"/applications/{run.run_id}").text
    for secret in SECRETS + ["gh_src", "authenticity_token", "<form id=\"app\"", "password"]:
        assert secret not in dump and secret not in pages, secret
    with sqlite3.connect(h.db) as connection:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(application_runs)")]
    assert columns == ["run_id", "application_key", "application_url", "company", "job_title", "job_id", "review_id",
                       "discovery_id", "execution_id", "submission_id", "previous_run_id", "workflow_state", "last_reason",
                       "created_at", "updated_at", "user_report_status", "user_report_note", "user_reported_at"]


def test_package_has_no_browser_network_or_background_code_and_sqlite_only_in_repository() -> None:
    for path in PACKAGE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not imported & {"playwright", "logging", "subprocess", "requests", "httpx", "urllib3", "asyncio", "sched",
                               "shelve", "pickle", "os"}, path.name
        if path.name != "repository.py":
            assert "sqlite3" not in imported, path.name
        calls = m8.called_attributes(path) | {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert not calls & (m8.FORBIDDEN_CALLS | m8.ACTION_CALLS | {"open", "write_text", "write_bytes", "Thread", "Timer",
                                                                     "print", "getenv"}), path.name
    assert not main_module.app.router.on_startup and not main_module.app.router.on_shutdown


# ==========================================================================
# Integration with the real Milestone 8 and 9 services (real Chromium, synthetic pages)
# ==========================================================================


class Live:
    def __init__(self, tmp_path: Path, monkeypatch, *, broken_tracking: bool = False) -> None:
        monkeypatch.setattr(m8, "Site", m9.SubmitSite)
        self.db = tmp_path / "jobcopilot.sqlite3"
        self.subs_repo = SubmissionRepository(self.db)
        self.subs_repo.initialize()
        if broken_tracking:
            (tmp_path / "broken").mkdir()
            self.tracking_repo = TrackingRepository(tmp_path / "broken")
        else:
            self.tracking_repo = TrackingRepository(self.db)
            self.tracking_repo.initialize()
        self.tracking = ApplicationTrackingService(self.tracking_repo, submissions=self.subs_repo)
        self.env = make_env(tmp_path, page(probe=False), tracker=lambda: self.tracking)
        self.subs = ApplicationSubmissionService(
            self.env.service, lambda: self.env.review, self.subs_repo, scanner=m8.fast_scan, clock=self.env.clock,
            outcome_timeout_s=1.5, call_timeout_s=60.0, tracker=lambda: self.tracking)
        self.tracking._browser_probe = self.env.service.browser_open

    def shutdown(self) -> None:
        self.subs.shutdown()
        self.env.service.shutdown()


@pytest.fixture
def live(tmp_path: Path, monkeypatch):
    environment = Live(tmp_path, monkeypatch)
    yield environment
    environment.shutdown()


def test_a_real_fill_and_submission_are_tracked_end_to_end(live: Live, monkeypatch) -> None:
    view = live.env.start()
    assert view.run_id and view.run_id.startswith("run_")
    assert live.tracking_repo.get_by_execution(view.execution_id).workflow_state == "awaiting_fill_confirmation"
    done = live.env.confirm(view, confirm_upload=True)
    assert done.state == "completed" and done.run_id == view.run_id
    assert live.tracking_repo.get(view.run_id).workflow_state == "filled"
    live.env.run_js("() => { document.getElementById('first_name').value = 'Alex'; }")
    prepared = live.subs.prepare(done.execution_id)
    assert prepared.state == "awaiting_final_confirmation"
    run = live.tracking_repo.get(view.run_id)
    assert run.workflow_state == "awaiting_final_confirmation" and run.submission_id == prepared.submission_id
    result = live.subs.confirm(prepared.submission_id, m9.request_for(prepared))
    assert result.state == "submitted" and len(live.env.site.posts) == 1  # the Milestone 9 one-shot click is unchanged
    run = live.tracking_repo.get(view.run_id)
    assert run.workflow_state == "submitted" and run.last_reason == "portal_evidence"
    assert [e.to_state for e in live.tracking_repo.events(run.run_id)] == [
        "approved", "page_verification", "awaiting_fill_confirmation", "filling", "verification", "filled",
        "submission_review", "awaiting_final_confirmation", "submission_confirmed", "submitted"]
    assert (run.company, run.job_title, run.application_url) == ("Example Co", "QA Engineer", URL)

    monkeypatch.setattr(main_module, "mapping_review_service", live.env.review)
    monkeypatch.setattr(main_module, "application_execution_service", live.env.service)
    monkeypatch.setattr(main_module, "application_submission_service", live.subs)
    monkeypatch.setattr(main_module, "application_tracking_service", live.tracking)
    client = TestClient(main_module.app)
    history = client.get("/applications").json()
    assert len(history["runs"]) == 1 and history["untracked_submissions"] == [] and history["tracking_error"] is None
    summary = history["runs"][0]
    assert summary["technical_submission"]["state"] == "submitted"
    assert summary["technical_submission"]["evidence_type"] == "confirmation_text"
    assert summary["user_report_status"] == "not_reported"
    detail = client.get(f"/applications/{run.run_id}", headers=HTML)
    assert detail.status_code == 200 and "Example Co" in detail.text and "submission confirmed" in detail.text
    assert "Application history" in client.get(f"/executions/{done.execution_id}", headers=HTML).text  # navigation link
    for secret in SECRETS:
        assert secret not in detail.text and secret not in db_dump(live.db)
    # The same history is readable by a fresh repository and service, as after a restart.
    reopened = ApplicationTrackingService(TrackingRepository(live.db), submissions=SubmissionRepository(live.db))
    assert reopened.detail(run.run_id).workflow_state == "submitted" and not reopened.detail(run.run_id).browser_open


def test_blocked_and_cancelled_fills_are_tracked_and_a_restart_interrupts_an_open_preview(live: Live) -> None:
    live.env.site.html = page(probe=False, extra='<input type="password" name="secret">')
    blocked = live.env.start()
    assert blocked.state == "blocked" and "password_field" in blocked.blocked_reasons
    run = live.tracking_repo.get(blocked.run_id)
    assert run.workflow_state == "blocked" and run.last_reason == "password_field"
    live.env.site.html = page(probe=False)
    view = live.env.start()
    assert view.state == "awaiting_execution_confirmation"
    cancelled = live.env.service.cancel(view.execution_id)
    assert cancelled.state == "cancelled"
    run = live.tracking_repo.get(view.run_id)
    assert run.workflow_state == "cancelled" and run.last_reason == "user_cancelled"
    assert run.previous_run_id == blocked.run_id  # the same application, run again
    preview = live.env.start()  # left open at the preview when the process ends
    assert live.tracking_repo.get(preview.run_id).workflow_state == "awaiting_fill_confirmation"
    restarted = TrackingRepository(live.db)
    assert restarted.initialize() == 1
    assert restarted.get(preview.run_id).workflow_state == "interrupted"
    assert restarted.get(blocked.run_id).workflow_state == "blocked"


def test_a_tracking_failure_never_changes_the_fill_or_the_submission(tmp_path: Path, monkeypatch) -> None:
    broken = Live(tmp_path, monkeypatch, broken_tracking=True)
    try:
        view = broken.env.start()
        assert view.state == "awaiting_execution_confirmation" and view.run_id is None
        done = broken.env.confirm(view, confirm_upload=True)
        assert done.state == "completed" and done.all_attempted_verified
        broken.env.run_js("() => { document.getElementById('first_name').value = 'Alex'; }")
        prepared = broken.subs.prepare(done.execution_id)
        assert prepared.state == "awaiting_final_confirmation"
        result = broken.subs.confirm(prepared.submission_id, m9.request_for(prepared))
        assert result.state == "submitted" and len(broken.env.site.posts) == 1
        assert broken.subs_repo.get(prepared.submission_id).state == "submitted"
        assert broken.tracking.last_error is not None  # the failure is recorded, not hidden
    finally:
        broken.shutdown()
