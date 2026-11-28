"""Milestone 8 tests: controlled, human-confirmed filling of approved fields.

Every browser test uses real Chromium against synthetic HTML served through
Playwright request routing at a fake Greenhouse URL, so no external network is
used. Candidate data is synthetic. A fixture test is NOT a live Greenhouse test.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml
from fastapi.testclient import TestClient

import app.main as main_module
from app.application_execution import fill_executor
from app.application_execution.approval_gate import ApprovalGateError, ineligibility, verify_approval
from app.application_execution.models import TERMINAL_STATES, TRANSITIONS, ConfirmRequest
from app.application_execution.service import (
    ApplicationExecutionService,
    ConfirmationRequiredError,
    ExecutionBusyError,
    ExecutionStateError,
)
from app.browser.browser_session import BrowserSession
from app.candidate_profile.service import ProfileService
from app.field_mapping.mapper import map_fields as real_map_fields
from app.field_mapping.models import FieldMappingResult
from app.form_discovery.dom_scan import scan_page
from app.form_discovery.service import FormDiscoveryService
from app.mapping_review.models import ApprovalArtifact, ApprovedFieldEntry, DecisionRequest
from app.mapping_review.service import MappingReviewService

GH = "job-boards.greenhouse.io"
URL = f"https://{GH}/example/jobs/1"
TITLE = "Job Application for QA Engineer at Example Co"
SYN = {
    "name": "Alex Example", "email": "alex@example.test", "phone": "+1 555 0100", "country": "Examplestan",
    "notice": "2 weeks", "linkedin": "https://www.linkedin.com/in/alex-example",
    "why": "Because the work is interesting (synthetic)", "auth": "Authorized (synthetic)",
}
PROFILE = {
    "profile_version": 1,
    "personal_information": {"full_name": SYN["name"], "email": SYN["email"], "phone": SYN["phone"]},
    "location": {"city": "Springfield", "region": None, "country": SYN["country"]},
    "professional_summary": None, "employment_history": [], "education": [], "skills": [], "certifications": [],
    "online_profiles": [{"label": "LinkedIn", "url": SYN["linkedin"]}],
    "resume_references": [{"label": "Main resume", "path": "candidate_data/resumes/main.pdf"}],
    "reusable_answers": [{"question": "Why do you want to work here?", "answer": SYN["why"],
                          "provenance": "user_verified", "verification_status": "verified"}],
    "application_preferences": {"work_authorization": SYN["auth"], "requires_sponsorship": False,
                                "willing_to_relocate": True, "desired_locations": [], "employment_types": [],
                                "salary_expectations": None, "notice_period": SYN["notice"]},
}
SECRETS = [SYN["name"], SYN["email"], SYN["phone"], SYN["linkedin"], SYN["why"], SYN["auth"], "hunter2"]

# --------------------------------------------------------------------------
# Synthetic application page
# --------------------------------------------------------------------------

PROBE = """
<script>
window.__log = [];
for (const el of document.querySelectorAll('input,select,textarea,button')) {
  for (const t of ['input','change','click','keydown','keypress','keyup','focus'])
    el.addEventListener(t, () => window.__log.push(t + ':' + (el.id || el.name || el.type)));
}
document.getElementById('app').addEventListener('submit', (e) => { window.__log.push('SUBMIT'); e.preventDefault(); });
</script>
"""

SNAPSHOT_JS = """
() => {
  const out = {};
  for (const el of document.querySelectorAll('input,select,textarea')) {
    const key = el.id || el.name || el.type;
    if (el.type === 'radio' || el.type === 'checkbox') out[key + '|' + (el.value || '')] = el.checked;
    else if (el.type === 'file') out[key] = Array.from(el.files).map(f => f.name).join(',');
    else out[key] = el.value;
  }
  return {values: out, log: window.__log};
}
"""


def page(*, extra: str = "", phone: str = "", name_attr: str = "", extra_head: str = "", probe: bool = True) -> str:
    return f"""<!doctype html><html><head><title>{TITLE}</title>{extra_head}</head><body>
<form id="app" action="/submit" method="post">
  <label for="first_name">First Name</label><input id="first_name" name="first_name" type="text" required>
  <label for="full_name">Full Name</label><input id="full_name" name="full_name" type="text" required {name_attr}>
  <label for="email">Email</label><input id="email" name="email" type="email" required>
  <label for="phone">Phone</label><input id="phone" name="phone" type="tel" {phone}>
  <label for="linkedin">LinkedIn Profile</label><input id="linkedin" name="linkedin" type="url">
  <label for="country">Country</label><select id="country" name="country">
    <option value="">Select...</option><option value="a">Examplestan</option><option value="b">Otherland</option></select>
  <fieldset><legend>Notice Period</legend>
    <label><input type="radio" name="np" value="a"> 2 weeks</label>
    <label><input type="radio" name="np" value="b"> 1 month</label></fieldset>
  <label for="why">Why do you want to work here?</label><textarea id="why" name="why"></textarea>
  <fieldset><legend>Resume/CV</legend><input type="file" id="resume" name="resume" accept=".pdf,.doc,.docx"></fieldset>
  <label for="city">City</label><input id="city" name="city" type="text" role="combobox" aria-expanded="false">
  <label for="gradyear">Graduation Year</label><input id="gradyear" name="gradyear" type="number">
  <label for="wa">Are you legally authorized to work in the US?</label><select id="wa" name="wa">
    <option value="">Select...</option><option value="y">Yes</option><option value="n">No</option></select>
  <label for="sp">Will you now or in the future require sponsorship?</label><select id="sp" name="sp">
    <option value="">Select...</option><option value="y">Yes</option><option value="n">No</option></select>
  <label for="gender">Gender</label><select id="gender" name="gender">
    <option value="">Select...</option><option value="m">Male</option><option value="f">Female</option></select>
  <label for="pw">Website Password (if applicable)</label><input id="pw" name="pw" type="text">
  {extra}
  <input type="hidden" name="authenticity_token" value="tok">
  <button type="submit" id="submit_btn">Submit Application</button>
</form>{PROBE if probe else ""}</body></html>"""


class Site:
    """Mutable page store served by request routing; tests change it between steps."""

    def __init__(self, html: str) -> None:
        self.html = html

    def handler(self, route, request) -> None:  # called on the browser thread
        parsed = urlparse(request.url)
        if parsed.hostname == GH:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        elif parsed.hostname == "evil.example":
            route.fulfill(status=200, content_type="text/html", body="<html><head><title>evil</title></head></html>")
        else:
            route.fulfill(status=200, content_type="text/html", body="")


def fast_scan(page_):
    return scan_page(page_, wait_ms=0)


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 10, 12, 0, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@dataclass
class Env:
    tmp: Path
    site: Site
    review: MappingReviewService
    service: ApplicationExecutionService
    profile_path: Path
    clock: Clock
    sessions: list = field(default_factory=list)
    report: object = None
    artifact: dict = field(default_factory=dict)
    review_id: str = ""

    def snapshot(self) -> dict:
        op = self.service._active
        return op.worker.call(lambda s: s._context.pages[0].evaluate(SNAPSHOT_JS))

    def run_js(self, js: str):
        op = self.service._active
        return op.worker.call(lambda s: s._context.pages[0].evaluate(js))

    def start(self):
        return self.service.start(self.artifact)

    def confirm(self, view, **kwargs):
        return self.service.confirm(view.execution_id, ConfirmRequest(confirm_fill=True, **kwargs))


def write_profile(path: Path, mutate=None) -> None:
    data = copy.deepcopy(PROFILE)
    if mutate:
        mutate(data)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


_REPORTS: dict[str, object] = {}


def discover_cached(html: str, factory) -> object:
    """Discovery of a fixed synthetic page is deterministic, so it is run once per distinct page."""
    if html not in _REPORTS:
        report = FormDiscoveryService(session_factory=factory, scanner=fast_scan).discover(URL)
        assert report.discovery_status in {"complete", "partial"}, report.issues
        _REPORTS[html] = report
    return _REPORTS[html].model_copy(deep=True)


def make_env(tmp_path: Path, html: str | None = None, *, profile_mutate=None, resume: bytes | None = b"%PDF synthetic",
             resume_name: str = "main.pdf", approve: bool = True, tracker=None) -> Env:
    """``tracker`` (Milestone 10) is passed through unchanged; the Milestone 8 tests never set it."""
    site = Site(html if html is not None else page())
    profile_path = tmp_path / "profile.yaml"
    write_profile(profile_path, profile_mutate)
    resumes = tmp_path / "candidate_data" / "resumes"
    resumes.mkdir(parents=True, exist_ok=True)
    if resume is not None:
        (resumes / resume_name).write_bytes(resume)
    clock = Clock()
    sessions: list = []

    class RoutedSession(BrowserSession):
        def __enter__(self):
            super().__enter__()
            self._context.route("**/*", site.handler)
            sessions.append(self)
            return self

    factory = RoutedSession
    review = MappingReviewService(profile_path, clock=clock)
    service = ApplicationExecutionService(
        lambda: review, lambda: ProfileService().load(profile_path), session_factory=factory, scanner=fast_scan,
        base_dir=tmp_path, clock=clock, tracker=tracker)
    env = Env(tmp=tmp_path, site=site, review=review, service=service, profile_path=profile_path, clock=clock,
              sessions=sessions)
    report = discover_cached(site.html, factory)
    env.report = report
    if approve:
        view = review.start(report)
        env.review_id = view.review_id
        for item in view.fields:
            if "approve" in item.allowed_actions:
                review.decide(view.review_id, item.field_id, DecisionRequest(action="approve"))
        env.artifact = review.complete(view.review_id).model_dump(mode="json")
    return env


@pytest.fixture
def env(tmp_path: Path):
    environment = make_env(tmp_path)
    yield environment
    environment.service.shutdown()


def by_label(view, label: str):
    return next(r for r in view.results if r.label == label)


def touched(log: list[str]) -> set[str]:
    return {entry.split(":", 1)[1] for entry in log if ":" in entry}


EXPECTED = {"full_name": SYN["name"], "email": SYN["email"], "phone": SYN["phone"], "linkedin": SYN["linkedin"],
            "why": SYN["why"]}


def all_text(value) -> str:
    return value.model_dump_json() if hasattr(value, "model_dump_json") else str(value)


# --------------------------------------------------------------------------
# Happy path: preview, confirmation, filling, read-back (tests 13-21, 38, 46-47, 51)
# --------------------------------------------------------------------------


def test_preview_is_built_and_nothing_is_changed_before_confirmation(env: Env) -> None:
    view = env.start()
    assert view.state == "awaiting_execution_confirmation"
    preview = view.preview
    assert preview and preview.approval_status == "valid" and preview.application_url == URL
    assert preview.job_title == "QA Engineer" and preview.company == "Example Co"
    labels = {f.label for f in preview.will_fill}
    assert {"Full Name", "Email", "Phone", "LinkedIn Profile", "Country", "Notice Period",
            "Why do you want to work here?", "Resume/CV"} == labels
    assert preview.upload and preview.upload.filename == "main.pdf" and preview.upload.confirmed is False
    assert {f.label for f in preview.restricted_fields} >= {"Gender", "Website Password (if applicable)"}
    assert any(f.label == "First Name" for f in preview.manual_fields)
    assert any(f.label == "City" for f in preview.skipped)  # unsupported combobox
    snap = env.snapshot()
    assert snap["log"] == [] and all(v in ("", False) for v in snap["values"].values() if v != "tok")
    for secret in SECRETS:
        assert secret not in all_text(view)  # views never contain candidate values
    env.service.cancel(view.execution_id)


def test_full_fill_populates_only_approved_fields_and_verifies_each(env: Env) -> None:
    profile_before = env.profile_path.read_bytes()
    view = env.confirm(env.start(), confirm_upload=True)
    assert view.state == "completed" and view.all_attempted_verified
    assert view.summary.attempted == 8 and view.summary.filled_verified == 8
    assert view.browser_open  # left open for the human
    snap = env.snapshot()
    values = snap["values"]
    for key, expected in EXPECTED.items():
        assert values[key] == expected
    assert values["country"] == "a" and values["np|a"] is True and values["np|b"] is False
    assert values["resume"] == "main.pdf"
    # Everything else is untouched.
    for key in ("first_name", "city", "gradyear", "wa", "sp", "gender", "pw"):
        assert values[key] == ""
    assert touched(snap["log"]) <= {"full_name", "email", "phone", "linkedin", "country", "np", "why", "resume"}
    assert not touched(snap["log"]) & {"first_name", "city", "gradyear", "wa", "sp", "gender", "pw", "submit_btn"}
    # Never submitted, never clicked a button or pressed a key.
    assert "SUBMIT" not in snap["log"] and not any(e.startswith(("keydown", "keypress", "keyup")) for e in snap["log"])
    assert "click:submit_btn" not in snap["log"]
    assert env.profile_path.read_bytes() == profile_before
    for secret in SECRETS:
        assert secret not in all_text(view)
    assert by_label(view, "Gender").status == "restricted"
    assert by_label(view, "City").status == "unsupported"
    assert by_label(view, "Graduation Year").status == "unsupported"
    assert by_label(view, "First Name").status == "manual_required"
    env.service.cancel(view.execution_id)


@pytest.mark.parametrize("label,key", [
    ("Full Name", "full_name"), ("Email", "email"), ("Phone", "phone"), ("LinkedIn Profile", "linkedin"),
    ("Why do you want to work here?", "why")])
def test_text_email_tel_url_and_textarea_are_filled_and_verified(env: Env, label: str, key: str) -> None:
    view = env.confirm(env.start())
    assert by_label(view, label).status == "filled_verified"
    assert env.snapshot()["values"][key] == EXPECTED[key]
    env.service.cancel(view.execution_id)


def test_select_uses_exact_option_and_radio_group_selects_exactly_one(env: Env) -> None:
    view = env.confirm(env.start())
    assert by_label(view, "Country").status == "filled_verified"
    assert by_label(view, "Notice Period").status == "filled_verified"
    values = env.snapshot()["values"]
    assert values["country"] == "a" and values["np|a"] and not values["np|b"]
    env.service.cancel(view.execution_id)


def test_confirmation_is_mandatory_and_a_second_confirmation_is_refused(env: Env) -> None:
    view = env.start()
    with pytest.raises(ConfirmationRequiredError):
        env.service.confirm(view.execution_id, ConfirmRequest())
    with pytest.raises(ConfirmationRequiredError):
        env.service.confirm(view.execution_id, ConfirmRequest(confirm_upload=True))
    assert env.service.view(view.execution_id).state == "awaiting_execution_confirmation"
    assert env.snapshot()["log"] == []
    done = env.confirm(view)
    assert done.state == "completed"
    with pytest.raises(ExecutionStateError):  # no re-filling
        env.confirm(view)
    env.service.cancel(view.execution_id)


# --------------------------------------------------------------------------
# Approval verification (tests 1-6)
# --------------------------------------------------------------------------


def test_missing_and_malformed_artifacts_are_rejected(env: Env) -> None:
    with pytest.raises(ApprovalGateError) as missing:
        env.service.start(None)
    assert missing.value.reason == "missing_artifact"
    with pytest.raises(ApprovalGateError) as malformed:
        env.service.start({"review_id": "x"})
    assert malformed.value.reason == "artifact_malformed"
    assert env.service._active is None  # nothing was created


def test_tampered_token_and_modified_approved_value_are_rejected(env: Env) -> None:
    bad = copy.deepcopy(env.artifact)
    bad["token"] = "v1." + "0" * 64
    with pytest.raises(ApprovalGateError) as error:
        env.service.start(bad)
    assert error.value.reason == "token_invalid"
    modified = copy.deepcopy(env.artifact)
    modified["approved_fields"][0]["approved_value"] = "Mallory"
    with pytest.raises(ApprovalGateError) as error:
        env.service.start(modified)
    assert error.value.reason == "token_invalid"
    assert env.service._active is None


def test_expired_approval_is_rejected(env: Env) -> None:
    env.clock.now += timedelta(minutes=61)
    with pytest.raises(ApprovalGateError) as error:
        env.start()
    assert error.value.reason == "expired"


def test_changed_profile_invalidates_the_approval(env: Env) -> None:
    write_profile(env.profile_path, lambda d: d["personal_information"].update(phone="+1 555 9999"))
    with pytest.raises(ApprovalGateError) as error:
        env.start()
    assert error.value.reason == "invalidated"


def test_changed_mapping_invalidates_the_approval(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    def drifting(report, profile):
        mapping = real_map_fields(report, profile)
        results = [r.model_copy(update={"explanation": "drifted"}) for r in mapping.results]
        return mapping.model_copy(update={"results": results})

    monkeypatch.setattr("app.mapping_review.service.map_fields", drifting)
    with pytest.raises(ApprovalGateError) as error:
        env.start()
    assert error.value.reason == "invalidated"


def test_approval_from_a_previous_process_instance_is_rejected(env: Env) -> None:
    other = MappingReviewService(env.profile_path, clock=env.clock)  # new process: new random key, no reviews
    service = ApplicationExecutionService(lambda: other, lambda: None, session_factory=BrowserSession)
    with pytest.raises(ApprovalGateError) as error:
        service.start(env.artifact)
    assert error.value.reason == "token_invalid"


def test_approval_invalidated_between_preview_and_confirmation_blocks_filling(env: Env) -> None:
    view = env.start()
    write_profile(env.profile_path, lambda d: d["personal_information"].update(email="other@example.test"))
    result = env.confirm(view)
    assert result.state == "blocked" and result.blocked_reasons == ["invalidated"]
    assert not result.browser_open and not result.results


def test_view_before_filling_revalidates_the_approval(env: Env) -> None:
    view = env.start()
    env.clock.now += timedelta(minutes=61)
    assert env.service.view(view.execution_id).state == "blocked"


# --------------------------------------------------------------------------
# Live page verification (tests 7-12)
# --------------------------------------------------------------------------


def relocated(path: str) -> str:
    """A page whose final location differs (history.replaceState), deterministic and with no network.

    Redirect responses are deliberately not used: Chromium follows a fulfilled 3xx internally and the
    redirected request bypasses Playwright routing, which would reach the real network."""
    return page(extra_head=f"<script>history.replaceState(null, '', '{path}');</script>")


def test_live_page_with_a_different_path_is_not_the_reviewed_page(env: Env) -> None:
    env.site.html = relocated("/example/jobs/2")
    view = env.start()
    assert view.state == "blocked" and view.blocked_reasons == ["path_changed"] and not view.browser_open


def test_a_final_url_outside_greenhouse_is_blocked(env: Env) -> None:
    """The browser cannot be routed to a non-resolvable host in this sandbox, so the verdict on the live
    discovery is checked directly: a final URL on another host never passes the live-page gate."""
    from app.application_execution.approval_gate import verify_approval as verify
    from app.form_discovery.builder import build_report
    from app.form_discovery.models import RawPageScan

    verified = verify(env.review, env.artifact)
    scan = RawPageScan(title=TITLE, final_url="https://evil.example/apply", form_count=1, controls=[])
    live = build_report(scan, discovery_id="discovery_x", requested_url=URL)
    outcome = env.service._live_problem(verified, live)
    assert outcome is not None and outcome.kind == "blocked" and "unexpected_redirect" in outcome.reasons
    on_greenhouse_but_other_job = live.model_copy(update={"discovery_status": "partial", "issues": [],
                                                          "final_url": f"https://{GH}/other/jobs/9"})
    assert env.service._live_problem(verified, on_greenhouse_but_other_job).reasons == ["path_changed"]
    off_site = live.model_copy(update={"discovery_status": "partial", "issues": []})
    assert env.service._live_problem(verified, off_site).reasons == ["redirect_host_not_allowed"]


def test_a_different_job_title_is_a_different_page(env: Env) -> None:
    env.site.html = page().replace(TITLE, "Job Application for Chef at Other Co")
    view = env.start()
    assert view.state == "blocked" and view.blocked_reasons == ["title_changed"]


def test_changed_label_aborts_the_whole_operation_before_any_field_changes(env: Env) -> None:
    env.site.html = page().replace(">Email<", ">Work Email<")
    view = env.start()
    assert view.state == "blocked"
    assert {"approved_field_changed", "fields_added", "fields_removed"} >= set(view.blocked_reasons)
    assert "approved_field_changed" in view.blocked_reasons and not view.browser_open and not view.results


def test_missing_target_field_aborts_the_whole_operation(env: Env) -> None:
    env.site.html = page().replace('<label for="phone">Phone</label><input id="phone" name="phone" type="tel" >', "")
    view = env.start()
    assert view.state == "blocked" and "approved_field_missing" in view.blocked_reasons


def test_a_new_restricted_question_on_the_live_page_aborts(env: Env) -> None:
    env.site.html = page(extra='<label for="vet">Veteran status</label><select id="vet" name="vet">'
                              '<option value="">Select...</option><option>Yes</option></select>')
    view = env.start()
    assert view.state == "blocked" and "fields_added" in view.blocked_reasons


def test_ambiguous_locator_is_skipped_not_guessed(tmp_path: Path) -> None:
    html = page().replace(
        '<label for="full_name">Full Name</label><input id="full_name" name="full_name" type="text" required >',
        '<label>Full Name <input name="dup" type="text"></label><label>Nickname <input name="dup" type="text"></label>')
    environment = make_env(tmp_path, html)
    try:
        view = environment.confirm(environment.start())
        assert by_label(view, "Full Name").status == "skipped" and by_label(view, "Full Name").reason == "locator_not_unique"
        assert by_label(view, "Email").status == "filled_verified"
        values = environment.snapshot()["values"]
        assert values["dup"] == ""  # neither duplicate was touched
    finally:
        environment.service.shutdown()


def test_stale_page_change_after_preview_blocks_filling(env: Env) -> None:
    view = env.start()
    env.site.html = page()  # same structure: still fine
    env.run_js("() => { document.getElementById('email').insertAdjacentHTML('afterend', "
                         "'<label for=\"extra\">Extra Question</label><input id=\"extra\" name=\"extra\" type=\"text\">'); }")
    result = env.confirm(view)
    assert result.state == "blocked" and "page_changed_since_preview" in result.blocked_reasons
    assert not result.browser_open and not result.results


# --------------------------------------------------------------------------
# Pre-existing values, restricted and unsupported fields (tests 22-30)
# --------------------------------------------------------------------------


def test_preexisting_value_is_skipped_never_overwritten_and_never_exposed(tmp_path: Path) -> None:
    environment = make_env(tmp_path, page(phone='value="000-secret-prefill"'))
    try:
        view = environment.start()
        assert [w.label for w in view.preview.preexisting_warnings] == ["Phone"]
        done = environment.confirm(view)
        assert by_label(done, "Phone").status == "preexisting_value_requires_review"
        assert environment.snapshot()["values"]["phone"] == "000-secret-prefill"
        assert "000-secret-prefill" not in all_text(done) and "000-secret-prefill" not in all_text(view)
        assert done.state == "completed" and by_label(done, "Email").status == "filled_verified"
    finally:
        environment.service.shutdown()


def test_value_typed_into_a_field_after_the_preview_is_not_overwritten(env: Env) -> None:
    view = env.start()
    env.run_js("() => { document.getElementById('phone').value = 'typed-by-user'; }")
    done = env.confirm(view)
    assert by_label(done, "Phone").status == "preexisting_value_requires_review"
    assert env.snapshot()["values"]["phone"] == "typed-by-user"
    env.service.cancel(view.execution_id)


class StubProvider:
    """Stands in for the review service so approved entries the real review would refuse can be injected.
    This exercises the defence-in-depth checks of the execution package itself."""

    def __init__(self, artifact: ApprovalArtifact, report) -> None:
        self.artifact, self.report = artifact, report

    def verify(self, artifact):
        return None

    def approved_discovery(self, artifact):
        return self.report.model_copy(deep=True)


def forged_artifact(report, picks: dict[str, str]) -> ApprovalArtifact:
    entries = []
    for item in report.fields:
        if item.label in picks:
            entries.append(ApprovedFieldEntry(
                field_id=item.field_id, field_label=item.label, control_type=item.control_type, decision="approved",
                approved_value=picks[item.label], value_source="candidate_profile",
                candidate_source_path="reusable_answers[0].answer", result_digest="0" * 64,
                decided_at=datetime(2026, 11, 10, tzinfo=UTC)))
    return ApprovalArtifact(
        review_id="review_forged", discovery_id=report.discovery_id, snapshot_digest="0" * 64,
        profile_fingerprint="0" * 64, mapping_rules_version="rules-x", completed_at=datetime(2026, 11, 10, tzinfo=UTC),
        expires_at=datetime(2030, 1, 1, tzinfo=UTC), total_fields=len(report.fields), approved_fields=entries,
        not_approved_fields=[], token="v1.forged")


def forged_service(env: Env, artifact: ApprovalArtifact) -> ApplicationExecutionService:
    return ApplicationExecutionService(
        lambda: StubProvider(artifact, env.report), lambda: None, session_factory=env.service._session_factory,
        scanner=fast_scan, base_dir=env.tmp)


@pytest.mark.parametrize("label,value", [
    ("Website Password (if applicable)", "hunter2"),
    ("Are you legally authorized to work in the US?", "Yes"),
    ("Will you now or in the future require sponsorship?", "No"),
    ("Gender", "Female"),
])
def test_an_approval_that_names_a_restricted_field_aborts_everything(env: Env, label: str, value: str) -> None:
    """Defence in depth: even if an upstream bug approved a restricted field, nothing at all is filled."""
    artifact = forged_artifact(env.report, {label: value, "Email": SYN["email"]})
    service = forged_service(env, artifact)
    try:
        view = service.start(artifact)
        assert view.state == "blocked" and view.blocked_reasons == ["approved_field_restricted"]
        assert not view.browser_open and not view.results
    finally:
        service.shutdown()


@pytest.mark.parametrize("label,value,key", [("City", "Springfield", "city"), ("Graduation Year", "2020", "gradyear")])
def test_unsupported_controls_are_never_touched_even_if_wrongly_approved(env: Env, label: str, value: str, key: str) -> None:
    artifact = forged_artifact(env.report, {label: value, "Email": SYN["email"]})
    service = forged_service(env, artifact)
    try:
        view = service.start(artifact)
        assert view.state == "awaiting_execution_confirmation"
        assert [w.label for w in view.preview.will_fill] == ["Email"]
        done = service.confirm(view.execution_id, ConfirmRequest(confirm_fill=True))
        assert by_label(done, label).status == "unsupported" and not by_label(done, label).attempted
        snap = service._active.worker.call(lambda s: s._context.pages[0].evaluate(SNAPSHOT_JS))
        assert snap["values"][key] == "" and key not in touched(snap["log"])
        assert snap["values"]["email"] == SYN["email"]
    finally:
        service.shutdown()


def test_planner_rules_for_incompatible_control_and_empty_value(env: Env) -> None:
    email = next(f for f in env.report.fields if f.label == "Email")
    entry = forged_artifact(env.report, {"Email": SYN["email"]}).approved_fields[0]
    assert ineligibility(email, entry) is None
    assert ineligibility(email, entry.model_copy(update={"control_type": "select"})) == ("skipped", "control_incompatible")
    assert ineligibility(email, entry.model_copy(update={"approved_value": "   "})) == ("skipped", "value_invalid")
    gender = next(f for f in env.report.fields if f.label == "Gender")
    assert ineligibility(gender, entry)[0] == "restricted"


def test_an_unavailable_select_option_is_skipped_not_replaced_by_the_first_option(env: Env) -> None:
    artifact = forged_artifact(env.report, {"Country": "Atlantis"})
    service = ApplicationExecutionService(
        lambda: StubProvider(artifact, env.report), lambda: None, session_factory=env.service._session_factory,
        scanner=fast_scan, base_dir=env.tmp)
    try:
        view = service.start(artifact)
        done = service.confirm(view.execution_id, ConfirmRequest(confirm_fill=True))
        assert by_label(done, "Country").status == "skipped" and by_label(done, "Country").reason == "option_unavailable"
        snap = service._active.worker.call(lambda s: s._context.pages[0].evaluate(SNAPSHOT_JS))
        assert snap["values"]["country"] == "" and snap["log"] == []
    finally:
        service.shutdown()


def patched_mapper(monkeypatch: pytest.MonkeyPatch, forced: dict[str, str]) -> None:
    """Make the mapper propose a value for labels it normally cannot (checkbox controls), so the
    execution package's checkbox support can be tested through the real review and approval."""

    def lying(report, profile):
        mapping = real_map_fields(report, profile)
        results = []
        for r in mapping.results:
            if r.field_label in forced:
                r = FieldMappingResult(**{**r.model_dump(), "mapping_status": "matched", "proposed_value": forced[r.field_label],
                                          "candidate_source_path": "reusable_answers[0].answer", "value_kind": "text",
                                          "confidence": "high", "match_basis": "reusable_answer", "manual_required": False,
                                          "issues": [], "explanation": "test"})
            results.append(r)
        return mapping.model_copy(update={"results": results})

    monkeypatch.setattr("app.mapping_review.service.map_fields", lying)


CHECKBOXES = ('<label><input type="checkbox" id="relocate" name="relocate"> Willing to relocate</label>'
              '<fieldset><legend>Languages</legend>'
              '<label><input type="checkbox" name="langs" value="en"> English</label>'
              '<label><input type="checkbox" name="langs" value="fr"> French</label></fieldset>')


def test_checkbox_and_checkbox_group_check_only_the_approved_choice(tmp_path: Path, monkeypatch) -> None:
    patched_mapper(monkeypatch, {"Willing to relocate": "Willing to relocate", "Languages": "French"})
    environment = make_env(tmp_path, page(extra=CHECKBOXES))
    try:
        view = environment.confirm(environment.start())
        assert by_label(view, "Willing to relocate").status == "filled_verified"
        assert by_label(view, "Languages").status == "filled_verified"
        values = environment.snapshot()["values"]
        assert values["relocate|on"] is True and values["langs|fr"] is True and values["langs|en"] is False
    finally:
        environment.service.shutdown()


def test_checkbox_requires_exact_evidence_and_preexisting_state_is_respected(tmp_path: Path, monkeypatch) -> None:
    patched_mapper(monkeypatch, {"Willing to relocate": "Yes"})  # not the checkbox's own label: no inference
    environment = make_env(tmp_path, page(extra=CHECKBOXES))
    try:
        view = environment.confirm(environment.start())
        assert by_label(view, "Willing to relocate").status == "skipped"
        assert environment.snapshot()["values"]["relocate|on"] is False
    finally:
        environment.service.shutdown()


def test_a_checked_checkbox_is_a_preexisting_value(tmp_path: Path, monkeypatch) -> None:
    patched_mapper(monkeypatch, {"Willing to relocate": "Willing to relocate"})
    environment = make_env(tmp_path, page(extra=CHECKBOXES.replace('id="relocate"', 'id="relocate" checked')))
    try:
        done = environment.confirm(environment.start())
        assert by_label(done, "Willing to relocate").status == "preexisting_value_requires_review"
        assert environment.snapshot()["values"]["relocate|on"] is True  # never toggled
    finally:
        environment.service.shutdown()


# --------------------------------------------------------------------------
# Resume upload (tests 31-37)
# --------------------------------------------------------------------------


def test_resume_uploads_only_with_its_own_confirmation(env: Env) -> None:
    view = env.start()
    done = env.confirm(view)  # fill confirmed, upload NOT confirmed
    assert by_label(done, "Resume/CV").status == "manual_required" and by_label(done, "Resume/CV").reason == "upload_not_confirmed"
    assert env.snapshot()["values"]["resume"] == ""
    assert by_label(done, "Email").status == "filled_verified"
    env.service.cancel(view.execution_id)


def test_confirmed_resume_upload_is_verified_by_read_back(env: Env) -> None:
    done = env.confirm(env.start(), confirm_upload=True)
    assert by_label(done, "Resume/CV").status == "filled_verified"
    assert env.snapshot()["values"]["resume"] == "main.pdf"
    assert str(env.tmp) not in all_text(done)  # no filesystem path is ever reported
    env.service.cancel(done.execution_id)


@pytest.mark.parametrize("path,resume_name,reason", [
    ("candidate_data/resumes/missing.pdf", "main.pdf", "resume_file_missing"),
    ("candidate_data/resumes/../../outside.pdf", "main.pdf", "resume_path_rejected"),
    ("../outside.pdf", "main.pdf", "resume_path_rejected"),
    ("C:\\Windows\\win.ini", "main.pdf", "resume_path_rejected"),
    ("/etc/passwd", "main.pdf", "resume_path_rejected"),
    ("candidate_data/resumes/notes.exe", "notes.exe", "resume_extension_not_accepted"),
])
def test_unsafe_or_unusable_resume_references_stay_manual(tmp_path: Path, path: str, resume_name: str, reason: str) -> None:
    (tmp_path / "outside.pdf").write_bytes(b"%PDF outside")
    environment = make_env(
        tmp_path, profile_mutate=lambda d: d["resume_references"][0].update(path=path), resume_name=resume_name)
    try:
        view = environment.start()
        assert view.preview.upload is None
        assert any(f.label == "Resume/CV" and f.reason == reason for f in view.preview.manual_fields)
        done = environment.confirm(view, confirm_upload=True)
        assert by_label(done, "Resume/CV").status == "manual_required"
        assert environment.snapshot()["values"]["resume"] == ""
    finally:
        environment.service.shutdown()


def test_changing_the_resume_reference_after_review_invalidates_the_approval(env: Env) -> None:
    view = env.start()
    write_profile(env.profile_path, lambda d: d["resume_references"][0].update(path="candidate_data/resumes/other.pdf"))
    assert env.confirm(view).state == "blocked"


def test_resume_file_changed_after_preview_is_not_uploaded(env: Env) -> None:
    view = env.start()
    (env.tmp / "candidate_data" / "resumes" / "main.pdf").write_bytes(b"%PDF replaced after preview")
    done = env.confirm(view, confirm_upload=True)
    assert by_label(done, "Resume/CV").reason == "resume_file_changed"
    assert env.snapshot()["values"]["resume"] == ""
    env.service.cancel(view.execution_id)


def test_oversized_resume_is_rejected(tmp_path: Path) -> None:
    environment = make_env(tmp_path, resume=b"0" * (10 * 1024 * 1024 + 1))
    try:
        view = environment.start()
        assert any(f.reason == "resume_file_too_large" for f in view.preview.manual_fields)
    finally:
        environment.service.shutdown()


# --------------------------------------------------------------------------
# Verification, failure, gates, cancellation, duplicates (tests 39-45)
# --------------------------------------------------------------------------


def test_read_back_mismatch_stops_filling_and_reports_partial(tmp_path: Path) -> None:
    html = page().replace("</form>", "</form><script>document.getElementById('email').addEventListener("
                                     "'input', e => { e.target.value = e.target.value.toUpperCase(); });</script>")
    environment = make_env(tmp_path, html)
    try:
        view = environment.confirm(environment.start(), confirm_upload=True)
        assert view.state == "partial" and not view.all_attempted_verified
        statuses = {r.label: r.status for r in view.results}
        assert statuses["Email"] == "verification_mismatch"
        assert statuses["Full Name"] == "filled_verified"  # earlier fields stay recorded
        assert statuses["Phone"] == "not_attempted" and statuses["Country"] == "not_attempted"
        assert environment.snapshot()["values"]["phone"] == ""  # nothing after the failure was touched
        assert SYN["email"].upper() not in all_text(view)
    finally:
        environment.service.shutdown()


def test_late_page_script_changing_a_value_is_caught_by_the_final_verification_pass(tmp_path: Path) -> None:
    html = page().replace("</form>", "</form><script>document.getElementById('why').addEventListener("
                                     "'input', () => { setTimeout(() => { document.getElementById('full_name').value = 'x'; }, 0); });"
                                     "</script>")
    environment = make_env(tmp_path, html)
    try:
        view = environment.confirm(environment.start())
        assert view.state == "partial"
        assert by_label(view, "Full Name").status == "verification_mismatch"
        assert "verification" in environment.service._active.history
    finally:
        environment.service.shutdown()


def test_fill_error_stops_and_is_not_retried(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    real = fill_executor.execute

    def flaky(operation, target):
        calls.append(operation.field_id)
        if len(calls) == 2:
            raise fill_executor.FillError("fill_error")
        real(operation, target)

    monkeypatch.setattr(fill_executor, "execute", flaky)
    view = env.confirm(env.start())
    assert view.state == "partial" and len(calls) == 2
    assert view.summary.filled_verified == 1 and view.summary.failed == 1 and view.summary.not_attempted >= 1
    env.service.cancel(view.execution_id)


def test_visible_captcha_on_the_live_page_blocks_and_releases_the_browser(env: Env) -> None:
    env.site.html = page(extra='<iframe src="https://www.google.com/recaptcha/api2/anchor" title="reCAPTCHA" '
                               'width="300" height="80"></iframe>')
    view = env.start()
    assert view.state == "blocked" and "captcha_challenge" in view.blocked_reasons
    assert not view.browser_open and not view.results
    assert all(s._context is None for s in env.sessions[1:])  # every execution browser was released


@pytest.mark.parametrize("extra,code", [
    ('<input type="password" name="secret">', "password_field"),
    ('<input type="text" name="otp" autocomplete="one-time-code">', "otp_field"),
])
def test_password_and_otp_prompts_on_the_live_page_block(env: Env, extra: str, code: str) -> None:
    env.site.html = page(extra=extra)
    view = env.start()
    assert view.state == "blocked" and code in view.blocked_reasons and not view.browser_open


def test_login_wall_location_blocks(env: Env) -> None:
    env.site.html = relocated("/users/sign_in")
    view = env.start()
    assert view.state == "blocked" and "login_required" in view.blocked_reasons


def test_captcha_appearing_after_the_preview_blocks_filling(env: Env) -> None:
    view = env.start()
    env.run_js("() => { document.body.insertAdjacentHTML('beforeend', "
               "'<iframe src=\"https://www.google.com/recaptcha/api2/anchor\" title=\"reCAPTCHA\" width=\"300\" height=\"80\"></iframe>'); }")
    done = env.confirm(view)
    assert done.state == "blocked" and "captcha_challenge" in done.blocked_reasons and not done.browser_open
    assert not done.results


def test_navigation_failure_is_a_failed_operation_and_releases_resources(tmp_path: Path) -> None:
    environment = make_env(tmp_path)
    try:
        class Broken(BrowserSession):
            def open_interactive_page(self, url):
                from app.browser.browser_session import BrowserNavigationError
                raise BrowserNavigationError("boom")
            def __enter__(self):
                super().__enter__()
                environment.sessions.append(self)
                return self

        environment.service._session_factory = Broken
        view = environment.start()
        assert view.state == "failed" and view.blocked_reasons == ["browser_error"] and not view.browser_open
        assert environment.sessions[-1]._context is None
    finally:
        environment.service.shutdown()


def test_browser_launch_failure_is_reported_as_failed(env: Env) -> None:
    class NoBrowser:
        def __enter__(self):
            raise RuntimeError("no chromium")

    env.service._session_factory = NoBrowser
    view = env.start()
    assert view.state == "failed" and not view.browser_open


def test_cancel_before_filling_releases_the_browser_and_changes_nothing(env: Env) -> None:
    view = env.start()
    session = env.sessions[-1]
    done = env.service.cancel(view.execution_id)
    assert done.state == "cancelled" and not done.browser_open and session._context is None
    with pytest.raises(ExecutionStateError):
        env.confirm(view)


def test_cancel_during_filling_stops_after_the_current_field(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    real = fill_executor.execute
    seen: list[str] = []

    def cancelling(operation, target):
        real(operation, target)
        seen.append(operation.field_id)
        if len(seen) == 2:
            env.service.cancel(env.service._active.id)

    monkeypatch.setattr(fill_executor, "execute", cancelling)
    view = env.confirm(env.start())
    assert view.state == "cancelled" and not view.browser_open
    assert view.summary.filled_verified == 2 and view.summary.not_attempted >= 1  # results are preserved


def test_a_second_operation_cannot_start_or_confirm_while_one_is_filling(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    started, release = threading.Event(), threading.Event()
    real = fill_executor.execute

    def slow(operation, target):
        started.set()
        release.wait(20)
        real(operation, target)

    monkeypatch.setattr(fill_executor, "execute", slow)
    view = env.start()
    result: dict = {}
    worker = threading.Thread(target=lambda: result.update(view=env.confirm(view)))
    worker.start()
    try:
        assert started.wait(20)
        assert env.service.view(view.execution_id).state == "filling"
        with pytest.raises(ExecutionBusyError):
            env.start()
        with pytest.raises(ExecutionStateError):
            env.confirm(view)
    finally:
        release.set()
        worker.join(60)
    assert result["view"].state == "completed"
    env.service.cancel(view.execution_id)


def test_starting_again_supersedes_an_idle_operation_and_releases_its_browser(env: Env) -> None:
    first = env.start()
    first_session = env.sessions[-1]
    second = env.start()
    assert second.execution_id != first.execution_id
    assert env.service.view(first.execution_id).state == "cancelled" and first_session._context is None
    env.service.cancel(second.execution_id)


def test_shutdown_releases_every_browser(env: Env) -> None:
    done = env.confirm(env.start())
    session = env.sessions[-1]
    assert done.browser_open
    env.service.shutdown()
    assert session._context is None and not env.service.view(done.execution_id).browser_open


def test_release_after_completion_keeps_the_results(env: Env) -> None:
    done = env.confirm(env.start())
    released = env.service.cancel(done.execution_id)
    assert released.state == "completed" and not released.browser_open and released.summary.filled_verified >= 7


# --------------------------------------------------------------------------
# State machine
# --------------------------------------------------------------------------


def test_state_machine_has_no_shortcut_around_verification_or_confirmation() -> None:
    assert "filling" not in TRANSITIONS["approval_check"] | TRANSITIONS["page_verification"] | TRANSITIONS["preview_pending"]
    assert TRANSITIONS["awaiting_execution_confirmation"] >= {"filling"}
    assert "awaiting_execution_confirmation" not in TRANSITIONS["approval_check"] | TRANSITIONS["page_verification"]
    assert "completed" not in TRANSITIONS["filling"]  # must pass through verification
    assert all(not TRANSITIONS[state] for state in TERMINAL_STATES)


def test_every_operation_passes_the_expected_states(env: Env) -> None:
    done = env.confirm(env.start())
    assert env.service._active.history == [
        "approval_check", "page_verification", "preview_pending", "awaiting_execution_confirmation", "filling",
        "verification", "completed"]
    with pytest.raises(RuntimeError):
        env.service._transition(env.service._active, "filling", "illegal")
    env.service.cancel(done.execution_id)


# --------------------------------------------------------------------------
# API and pages
# --------------------------------------------------------------------------


@pytest.fixture
def client(env: Env, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(main_module, "mapping_review_service", env.review)
    monkeypatch.setattr(main_module, "application_execution_service", env.service)
    return TestClient(main_module.app)


def test_api_flow_start_preview_confirm_cancel(env: Env, client: TestClient) -> None:
    assert client.post("/executions", content="").status_code == 422
    assert client.post("/executions", content="not json").status_code == 422
    forged = copy.deepcopy(env.artifact)
    forged["token"] = "v1." + "1" * 64
    assert client.post("/executions", json=forged).status_code == 403
    started = client.post("/executions", json=env.artifact)
    assert started.status_code == 201
    body = started.json()
    assert body["state"] == "awaiting_execution_confirmation" and body["preview"]["approval_status"] == "valid"
    execution_id = body["execution_id"]
    assert client.get(f"/executions/{execution_id}").json()["state"] == "awaiting_execution_confirmation"
    assert client.post(f"/executions/{execution_id}/confirm", json={}).status_code == 409  # no confirmation
    assert client.post(f"/executions/{execution_id}/confirm", json={"approved": True}).status_code == 422
    done = client.post(f"/executions/{execution_id}/confirm", json={"confirm_fill": True, "confirm_upload": True})
    assert done.status_code == 200 and done.json()["state"] == "completed"
    assert done.json()["all_attempted_verified"] is True
    for secret in SECRETS:
        assert secret not in done.text
    assert client.post(f"/executions/{execution_id}/confirm", json={"confirm_fill": True}).status_code == 409
    assert client.post(f"/executions/{execution_id}/cancel").json()["browser_open"] is False
    assert client.get("/executions/execution_nope").status_code == 404


def test_html_pages_and_form_flow(env: Env, client: TestClient) -> None:
    assert "Start controlled filling" in client.get("/executions/new").text
    started = client.post("/executions", data={"review_id": env.review_id}, follow_redirects=False)
    assert started.status_code == 303
    location = started.headers["location"]
    html = client.get(location, headers={"accept": "text/html"})
    assert html.status_code == 200 and "Will be filled" in html.text and "awaiting execution confirmation" in html.text
    assert "Fill approved fields" in html.text and "confirm_upload" in html.text
    for secret in SECRETS:
        assert secret not in html.text
    refused = client.post(location + "/confirm", data={})
    assert refused.status_code == 409 and "Explicit confirmation" in refused.text
    done = client.post(location + "/confirm", data={"confirm_fill": "yes", "confirm_upload": "yes"}, follow_redirects=True,
                       headers={"accept": "text/html"})
    assert done.status_code == 200 and "Per-field results" in done.text and "filled and verified" in done.text
    for secret in SECRETS:
        assert secret not in done.text
    client.post(location + "/cancel")


def test_unknown_review_and_cross_origin_are_refused(env: Env, client: TestClient) -> None:
    missing = client.post("/executions", data={"review_id": "review_nope"})
    assert missing.status_code == 404
    hostile = client.post("/executions", json=env.artifact, headers={"origin": "http://evil.example"})
    assert hostile.status_code == 403


# --------------------------------------------------------------------------
# Static and persistence guarantees (tests 46-50)
# --------------------------------------------------------------------------

PACKAGE = Path(main_module.__file__).parent / "application_execution"
FORBIDDEN_CALLS = {
    "click", "dblclick", "press", "type", "dispatch_event", "evaluate", "evaluate_handle", "submit", "requestSubmit",
    "tap", "hover", "focus", "blur", "drag_to", "uncheck", "set_checked", "route", "launch_persistent_context",
    "storage_state", "cookies", "add_cookies", "screenshot", "pdf", "expect_navigation", "go_back", "reload",
    "goto", "press_sequentially", "insert_text", "down", "up",
}
ACTION_CALLS = {"fill", "select_option", "check", "set_input_files"}


def called_attributes(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}


def test_package_never_clicks_submits_runs_scripts_or_keeps_browser_state() -> None:
    for path in PACKAGE.glob("*.py"):
        assert not called_attributes(path) & FORBIDDEN_CALLS, f"{path.name} uses a forbidden browser call"


def test_only_the_executor_may_change_a_control() -> None:
    for path in PACKAGE.glob("*.py"):
        used = called_attributes(path) & ACTION_CALLS
        if path.name == "fill_executor.py":
            assert used == ACTION_CALLS
        else:
            assert not used, f"{path.name} changes a control"


def test_package_has_no_sqlite_file_write_logging_or_environment_access() -> None:
    for path in PACKAGE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not imported & {"sqlite3", "logging", "shelve", "pickle", "tempfile", "shutil", "subprocess", "requests",
                               "httpx", "urllib3", "os"}, path.name
        calls = called_attributes(path) | {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert not calls & {"open", "write_text", "write_bytes", "mkdir", "unlink", "print", "getenv"}, path.name


def test_nothing_is_persisted_logged_or_written_during_a_full_run(tmp_path: Path, monkeypatch, caplog) -> None:
    environment = make_env(tmp_path)
    sqlite = (Path.cwd() / "data" / "jobcopilot.sqlite3").resolve()
    before_db = sqlite.stat().st_mtime_ns if sqlite.exists() else None
    before_files = {p for p in tmp_path.rglob("*")}
    profile_hash = hashlib.sha256(environment.profile_path.read_bytes()).hexdigest()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    caplog.set_level(logging.DEBUG)
    try:
        view = environment.confirm(environment.start(), confirm_upload=True)
        assert view.state == "completed"
        environment.service.cancel(view.execution_id)
    finally:
        environment.service.shutdown()
    assert list(cwd.iterdir()) == []  # no files written to the working directory
    assert {p for p in tmp_path.rglob("*")} == before_files | {cwd}
    assert hashlib.sha256(environment.profile_path.read_bytes()).hexdigest() == profile_hash
    assert (sqlite.stat().st_mtime_ns if sqlite.exists() else None) == before_db
    logged = " ".join(record.getMessage() for record in caplog.records)
    for secret in SECRETS:
        assert secret not in logged  # no candidate value reached any log record


def test_browser_context_is_temporary_and_non_persistent(env: Env) -> None:
    view = env.start()
    session = env.sessions[-1]
    assert session._context is not None and session._browser is not None
    # Same BrowserSession as every earlier milestone: launch() + new_context(), never a persistent profile.
    assert "launch_persistent_context" not in Path(main_module.__file__).with_name("browser").joinpath(
        "browser_session.py").read_text(encoding="utf-8")
    env.service.cancel(view.execution_id)
    assert session._context is None
