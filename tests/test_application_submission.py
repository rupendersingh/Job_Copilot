"""Milestone 9 tests: controlled, one-shot, explicitly confirmed application submission.

Every browser test uses real Chromium against synthetic Greenhouse-like pages served through Playwright
request routing at a fake Greenhouse URL. A local test receiver (``SubmitSite``) counts every form POST; no
real employer is ever contacted and no external network is used. Candidate data is synthetic.
"""

from __future__ import annotations

import ast
import sqlite3
import threading
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
import test_application_execution as m8
from app.application_submission import outcome_verifier, submit_executor
from app.application_submission import service as service_module
from app.application_submission.models import (
    LOCKING_STATES,
    TERMINAL_STATES,
    TRANSITIONS,
    ConfirmSubmissionRequest,
    ReconcileRequest,
    SubmissionRecord,
)
from app.application_submission.repository import (
    DuplicateSubmissionError,
    SubmissionRepository,
    SubmissionStoreError,
    application_key,
)
from app.application_tracking.repository import TrackingRepository
from app.application_submission.service import (
    ApplicationSubmissionService,
    ConfirmationMismatchError,
    ConfirmationRequiredError,
    ManualAttestationRequiredError,
    SubmissionBusyError,
    SubmissionNotFoundError,
    SubmissionStateError,
)
from test_application_execution import GH, SECRETS, URL, Env, make_env, page, write_profile

THANKS = ("<!doctype html><html><head><title>Application received</title></head><body>"
          "<h1>Thank you for applying</h1><p>Your application has been submitted.</p></body></html>")
ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "app" / "application_submission"


class SubmitSite(m8.Site):
    """Synthetic portal plus local test receiver. ``mode`` decides what the receiver answers to a form POST."""

    def __init__(self, html: str) -> None:
        super().__init__(html)
        self.mode = "confirm"
        self.posts: list[list[str]] = []
        self.hosts: set[str] = set()
        self.lock = threading.Lock()

    def handler(self, route, request) -> None:  # runs on the browser thread
        parsed = urlparse(request.url)
        with self.lock:
            self.hosts.add(parsed.hostname or "")
        if parsed.hostname == GH and request.method == "POST":
            with self.lock:
                self.posts.append(sorted(parse_qs(request.post_data or "").keys()))
            if self.mode == "confirm":
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=THANKS)
            elif self.mode == "nothing":  # the form comes back; nothing proves success
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
            elif self.mode == "text_but_form":  # confirmation words present but the form is still shown
                route.fulfill(status=200, content_type="text/html; charset=utf-8",
                              body=self.html.replace("<body>", "<body><p>Thank you for applying (draft saved)</p>"))
            elif self.mode == "redirect_away":
                route.fulfill(status=200, content_type="text/html; charset=utf-8",
                              body="<html><body><script>location.replace('https://evil.example/thanks')</script></body></html>")
            elif self.mode == "abort":
                route.abort()
            else:
                route.fulfill(status=500, content_type="text/html", body="<html><body>error</body></html>")
            return
        super().handler(route, request)


@dataclass
class Sub:
    env: Env
    subs: ApplicationSubmissionService
    repo: SubmissionRepository
    db: Path
    site: SubmitSite

    def completed(self, *, upload: bool = False):
        view = self.env.start()
        assert view.state == "awaiting_execution_confirmation", view
        done = self.env.confirm(view, confirm_upload=upload)
        assert done.state == "completed", done
        return done

    def ready(self, **kwargs):
        done = self.completed(**kwargs)
        return done, self.subs.prepare(done.execution_id)

    def js(self, script: str):
        return self.env.run_js(script)

    def type_first_name(self) -> None:
        self.js("() => { document.getElementById('first_name').value = 'Alex'; }")


def build(tmp_path: Path, monkeypatch, html: str | None = None, **service_kwargs) -> Sub:
    monkeypatch.setattr(m8, "Site", SubmitSite)
    env = make_env(tmp_path, html if html is not None else page(probe=False))
    db = tmp_path / "submissions.sqlite3"
    repo = SubmissionRepository(db)
    repo.initialize()
    kwargs = {"scanner": m8.fast_scan, "clock": env.clock, "outcome_timeout_s": 1.5, "call_timeout_s": 60.0}
    kwargs.update(service_kwargs)
    subs = ApplicationSubmissionService(env.service, lambda: env.review, repo, **kwargs)
    return Sub(env=env, subs=subs, repo=repo, db=db, site=env.site)


@pytest.fixture
def sub(tmp_path: Path, monkeypatch):
    s = build(tmp_path, monkeypatch)
    yield s
    s.subs.shutdown()
    s.env.service.shutdown()


def request_for(view, **override) -> ConfirmSubmissionRequest:
    data = dict(confirm_reviewed=True, confirm_target_correct=True, confirm_submit=True,
                binding_digest=view.preview.binding_digest,
                attested_manual_fields=[u.attest_key for u in view.preview.unresolved_required])
    data.update(override)
    return ConfirmSubmissionRequest(**data)


def ready_attested(sub: Sub):
    """Completed fill, the user types the one required field JobCopilot cannot fill, final review prepared."""
    done = sub.completed()
    sub.type_first_name()
    return done, sub.subs.prepare(done.execution_id)


def db_dump(path: Path) -> str:
    with sqlite3.connect(path) as connection:
        return repr(connection.execute("SELECT * FROM application_submissions").fetchall())


# ==========================================================================
# Preparation, preview and the pre-submission gates
# ==========================================================================


def test_prepare_builds_the_exact_final_review_without_submitting(sub: Sub) -> None:
    done, view = sub.ready(upload=True)
    assert view.state == "awaiting_final_confirmation"
    p = view.preview
    assert (p.company, p.job_title) == ("Example Co", "QA Engineer")
    assert p.application_url == URL and p.destination == f"{GH}/example/jobs/1"
    assert p.submit_control_label == "Submit Application"
    assert p.verified_filled_count == done.summary.filled_verified >= 4
    assert "uploaded and verified: main.pdf" in p.resume_status
    assert [u.label for u in p.unresolved_required] == ["First Name"]  # a required field JobCopilot did not fill
    assert any("attestation" in w for w in p.warnings)
    assert sub.site.posts == []  # nothing was submitted
    blob = view.model_dump_json()
    assert not any(secret in blob for secret in SECRETS)  # no candidate values in the preview
    assert str(sub.env.tmp) not in blob  # and no file path


def test_a_changed_approved_value_blocks_and_nothing_is_repaired(sub: Sub) -> None:
    done = sub.completed()
    sub.js("() => { document.getElementById('email').value = 'changed@example.test'; }")
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and "approved_value_changed" in view.reasons
    assert sub.js("() => document.getElementById('email').value") == "changed@example.test"  # not repaired
    assert sub.site.posts == []


def test_a_value_changed_after_the_preview_blocks_the_click(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.js("() => { document.getElementById('phone').value = '000'; }")
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "approved_value_changed" in result.reasons
    assert sub.site.posts == []


def test_required_manual_field_without_attestation_blocks_submission(sub: Sub) -> None:
    done, view = sub.ready()  # first_name is required and the user has not completed it
    with pytest.raises(ManualAttestationRequiredError):
        sub.subs.confirm(view.submission_id, request_for(view, attested_manual_fields=[]))
    assert sub.subs.view(view.submission_id).state == "awaiting_final_confirmation"
    assert sub.site.posts == []


def test_an_attested_field_that_is_empty_blocks(sub: Sub) -> None:
    done, view = sub.ready()  # the user ticks "completed" but typed nothing
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "attested_field_empty" in result.reasons
    assert sub.site.posts == []


def test_attesting_an_unknown_field_is_rejected(sub: Sub) -> None:
    done, view = ready_attested(sub)
    with pytest.raises(ConfirmationMismatchError):
        sub.subs.confirm(view.submission_id, request_for(view, attested_manual_fields=["0" * 16 + ":1", "f" * 16 + ":9"]))
    assert sub.site.posts == []


def test_restricted_required_question_is_never_filled_and_needs_the_users_own_attestation(tmp_path, monkeypatch) -> None:
    extra = ('<label for="sp2">Will you require visa sponsorship?</label><select id="sp2" name="sp2" required>'
             '<option value="">Select...</option><option value="y">Yes</option><option value="n">No</option></select>')
    s = build(tmp_path, monkeypatch, page(extra=extra, probe=False))
    try:
        done = s.completed()
        assert s.js("() => document.getElementById('sp2').value") == ""  # JobCopilot never touched it
        s.type_first_name()
        view = s.subs.prepare(done.execution_id)
        by_label = {u.label: u for u in view.preview.unresolved_required}
        assert by_label["Will you require visa sponsorship?"].reason == "restricted"
        assert not any("sponsorship" in (r.label or "") and r.status == "filled_verified" for r in done.results)
        with pytest.raises(ManualAttestationRequiredError):
            s.subs.confirm(view.submission_id, request_for(view, attested_manual_fields=[by_label["First Name"].attest_key]))
        s.js("() => { document.getElementById('sp2').value = 'n'; }")  # the user answers it themselves
        result = s.subs.confirm(view.submission_id, request_for(view))
        assert result.state == "submitted" and len(s.site.posts) == 1
        assert result.manual_attested_count == 2
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_unsupported_required_control_needs_a_human_handoff(tmp_path, monkeypatch) -> None:
    extra = ('<label for="cb2">Preferred city</label><input id="cb2" name="cb2" type="text" role="combobox" '
             'aria-expanded="false" required>')
    s = build(tmp_path, monkeypatch, page(extra=extra, probe=False))
    try:
        done = s.completed()
        s.type_first_name()
        view = s.subs.prepare(done.execution_id)
        reasons = {u.label: u.reason for u in view.preview.unresolved_required}
        assert reasons["Preferred city"] == "unsupported"
        with pytest.raises(ManualAttestationRequiredError):
            s.subs.confirm(view.submission_id, request_for(view, attested_manual_fields=[
                u.attest_key for u in view.preview.unresolved_required if u.label != "Preferred city"]))
        assert s.site.posts == []
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


@pytest.mark.parametrize("script,code", [
    ("() => document.body.insertAdjacentHTML('beforeend', '<input type=\"password\" name=\"secret\">')", "password_field"),
    ("() => document.body.insertAdjacentHTML('beforeend', '<input type=\"text\" name=\"otp\" autocomplete=\"one-time-code\">')",
     "otp_field"),
    ("() => document.body.insertAdjacentHTML('beforeend', '<iframe src=\"https://www.google.com/recaptcha/api2/anchor\" "
     "title=\"reCAPTCHA\" width=\"300\" height=\"80\"></iframe>')", "captcha_challenge"),
    ("() => history.replaceState(null, '', '/users/sign_in')", "login_required"),
])
def test_gates_block_preparation_and_never_click(sub: Sub, script: str, code: str) -> None:
    done = sub.completed()
    sub.js(script)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and code in view.reasons
    assert sub.site.posts == []


def test_a_gate_appearing_after_the_preview_blocks_the_click(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.js("() => document.body.insertAdjacentHTML('beforeend', '<input type=\"password\" name=\"secret\">')")
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "password_field" in result.reasons
    assert sub.site.posts == []


@pytest.mark.parametrize("script,code", [
    ("() => document.getElementById('app').insertAdjacentHTML('beforeend', '<button type=\"submit\">Submit Application</button>')",
     "submit_control_ambiguous"),
    ("() => document.getElementById('app').insertAdjacentHTML('beforeend', '<input type=\"submit\" value=\"Send\">')",
     "submit_control_ambiguous"),
    ("() => document.getElementById('submit_btn').remove()", "submit_control_missing"),
    ("() => { document.getElementById('submit_btn').disabled = true; }", "submit_control_not_enabled"),
    ("() => { document.getElementById('submit_btn').textContent = 'Apply now'; }", "submit_control_name_unrecognized"),
])
def test_submit_control_must_be_unique_visible_enabled_and_recognised(sub: Sub, script: str, code: str) -> None:
    done = sub.completed()
    sub.type_first_name()
    sub.js(script)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and code in view.reasons
    assert sub.site.posts == []


def test_hidden_and_non_submit_buttons_do_not_make_the_control_ambiguous(sub: Sub) -> None:
    done = sub.completed()
    sub.type_first_name()
    sub.js("() => document.getElementById('app').insertAdjacentHTML('beforeend', "
           "'<button type=\"button\">Add another</button><button type=\"submit\" style=\"display:none\">Save draft</button>')")
    assert sub.subs.prepare(done.execution_id).state == "awaiting_final_confirmation"


def test_form_posting_outside_greenhouse_blocks(sub: Sub) -> None:
    done = sub.completed()
    sub.type_first_name()
    sub.js("() => { document.getElementById('app').action = 'https://collector.example/steal'; }")
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and "form_action_host_not_allowed" in view.reasons
    assert sub.site.posts == []


# ==========================================================================
# Approval, execution and page identity
# ==========================================================================


def test_expired_approval_blocks(sub: Sub) -> None:
    done = sub.completed()
    sub.env.clock.now += timedelta(minutes=61)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and "expired" in view.reasons and sub.site.posts == []


def test_modified_profile_blocks(sub: Sub) -> None:
    done = sub.completed()
    write_profile(sub.env.profile_path, lambda d: d["personal_information"].update(full_name="Someone Else"))
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and view.reasons and sub.site.posts == []


def test_tampered_or_modified_approval_blocks(sub: Sub) -> None:
    done = sub.completed()
    op = sub.env.service._ops[done.execution_id]
    handoff = op.handoff
    artifact = handoff.verified.artifact
    tampered = replace(handoff, verified=replace(handoff.verified, artifact=artifact.model_copy(update={"token": "0" * 64})))
    op.handoff = tampered
    assert sub.subs.prepare(done.execution_id).reasons == ["token_invalid"]
    edited = artifact.approved_fields[0].model_copy(update={"approved_value": "Forged Value"})
    forged = artifact.model_copy(update={"approved_fields": [edited, *artifact.approved_fields[1:]]})
    op.handoff = replace(handoff, verified=replace(handoff.verified, artifact=forged))
    assert sub.subs.prepare(done.execution_id).reasons == ["token_invalid"]
    assert sub.site.posts == []


def test_missing_or_unusable_execution_cannot_be_submitted(sub: Sub) -> None:
    with pytest.raises(SubmissionStateError):
        sub.subs.prepare("execution_nope")
    view = sub.env.start()  # awaiting the fill confirmation: not completed
    with pytest.raises(SubmissionStateError):
        sub.subs.prepare(view.execution_id)
    done = sub.env.confirm(view)
    sub.env.service.cancel(done.execution_id)  # the browser is released: the handoff is gone
    with pytest.raises(SubmissionStateError):
        sub.subs.prepare(done.execution_id)
    assert sub.site.posts == []


@pytest.mark.parametrize("script,code", [
    ("() => { document.title = 'Job Application for Janitor at Other Corp'; }", "title_changed"),
    ("() => history.replaceState(null, '', '/other/jobs/9')", "path_changed"),
])
def test_wrong_job_identity_blocks(sub: Sub, script: str, code: str) -> None:
    done = sub.completed()
    sub.js(script)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and code in view.reasons and sub.site.posts == []


def test_unexpected_host_blocks(tmp_path, monkeypatch) -> None:
    s = build(tmp_path, monkeypatch,
              scanner=lambda p: m8.fast_scan(p).model_copy(update={"final_url": "https://evil.example/example/jobs/1"}))
    try:
        # The fill itself uses the real scanner (the env's); only the submission step sees the foreign host.
        done = s.completed()
        view = s.subs.prepare(done.execution_id)
        assert view.state == "blocked" and view.reasons and s.site.posts == []
    finally:
        s.subs.shutdown(); s.env.service.shutdown()


def test_a_changed_page_structure_blocks(sub: Sub) -> None:
    done = sub.completed()
    sub.js("() => document.getElementById('app').insertAdjacentHTML('afterbegin', "
           "'<label for=\"x1\">Extra question</label><input id=\"x1\" name=\"x1\" type=\"text\">')")
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and "fields_added" in view.reasons and sub.site.posts == []
    assert "added: Extra question [text]" in view.message  # the user is told what changed (labels only)


# Greenhouse removes the file input once the user attaches a file and shows a chip with a Remove button.
ATTACH_MANUALLY = ("() => { const f = document.getElementById('resume'); "
                   "f.insertAdjacentHTML('afterend', '<span class=\"chip\">my_cv.pdf</span>"
                   "<button type=\"button\">Remove</button>'); f.remove(); }")
DETACH = ("() => { document.querySelector('.chip').nextElementSibling.remove(); "
          "document.querySelector('.chip').outerHTML = "
          "'<input type=\"file\" id=\"resume\" name=\"resume\" accept=\".pdf,.doc,.docx\">'; }")


def test_a_file_the_user_attached_themselves_is_tolerated_and_must_be_attested(sub: Sub) -> None:
    done = sub.completed()  # JobCopilot did not upload the resume
    sub.type_first_name()
    sub.js(ATTACH_MANUALLY)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "awaiting_final_confirmation", view
    by_label = {u.label: u for u in view.preview.unresolved_required}
    assert by_label["Resume/CV"].reason == "file_attached_by_you" and by_label["Resume/CV"].control_type == "file"
    assert "attached by you, not inspected by JobCopilot: Resume/CV" in view.preview.resume_status
    assert "my_cv.pdf" not in view.model_dump_json()  # nothing the user attached is read or shown
    with pytest.raises(ManualAttestationRequiredError):  # attesting the typed field alone is not enough
        sub.subs.confirm(view.submission_id, request_for(view, attested_manual_fields=[by_label["First Name"].attest_key]))
    assert sub.site.posts == []
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "submitted" and len(sub.site.posts) == 1
    assert result.manual_attested_count == 2


def test_a_file_jobcopilot_uploaded_that_disappears_still_blocks(sub: Sub) -> None:
    done = sub.completed(upload=True)
    sub.type_first_name()
    sub.js(ATTACH_MANUALLY)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and {"approved_field_missing", "fields_removed"} <= set(view.reasons)
    assert "removed: Resume/CV [file]" in view.message
    assert sub.site.posts == []


def test_any_other_removed_field_still_blocks_and_is_named(sub: Sub) -> None:
    done = sub.completed()
    sub.type_first_name()
    sub.js("() => { document.getElementById('why').remove(); }")  # an approved text field
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and {"approved_field_missing", "fields_removed"} <= set(view.reasons)
    assert "removed: Why do you want to work here? [textarea]" in view.message
    assert sub.site.posts == []


def test_a_manual_attachment_does_not_excuse_an_added_field(sub: Sub) -> None:
    done = sub.completed()
    sub.type_first_name()
    sub.js(ATTACH_MANUALLY)
    sub.js("() => document.getElementById('app').insertAdjacentHTML('afterbegin', "
           "'<label for=\"x1\">Extra question</label><input id=\"x1\" name=\"x1\" type=\"text\">')")
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "blocked" and view.reasons == ["fields_added"] and sub.site.posts == []


@pytest.mark.parametrize("first,then", [(None, ATTACH_MANUALLY), (ATTACH_MANUALLY, DETACH)])
def test_attaching_or_detaching_after_the_preview_invalidates_the_confirmation(sub: Sub, first, then) -> None:
    done = sub.completed()
    sub.type_first_name()
    if first:
        sub.js(first)
    view = sub.subs.prepare(done.execution_id)
    assert view.state == "awaiting_final_confirmation", view
    sub.js(then)
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "page_changed_since_review" in result.reasons and sub.site.posts == []


def test_milestone_8_comparison_never_tolerates_a_removed_file_field(sub: Sub) -> None:
    from app.application_execution.page_verifier import compare_structure
    report = sub.env.report
    live = report.model_copy(update={"fields": [f for f in report.fields if f.element_id != "resume"]})
    strict = compare_structure(report, live, [])
    assert strict.problems == ["fields_removed"] and strict.removed_files == []
    tolerant = compare_structure(report, live, [], tolerate_removed_files=True)
    assert tolerant.ok and [f.element_id for f in tolerant.removed_files] == ["resume"]
    resume_id = next(f.field_id for f in report.fields if f.element_id == "resume")
    operated = compare_structure(report, live, [resume_id], tolerate_removed_files=True, operated_ids={resume_id})
    assert {"approved_field_missing", "fields_removed"} <= set(operated.problems)


# ==========================================================================
# Explicit final authorization
# ==========================================================================


def test_no_submission_before_final_confirmation(sub: Sub) -> None:
    done, view = ready_attested(sub)
    for _ in range(3):  # reloading the review page, over and over, never submits or changes state
        assert sub.subs.view(view.submission_id).state == "awaiting_final_confirmation"
    assert sub.site.posts == []
    assert sub.repo.get(view.submission_id).state == "awaiting_final_confirmation"
    assert sub.repo.locking_record(application_key(URL)) is None


@pytest.mark.parametrize("missing", ["confirm_reviewed", "confirm_target_correct", "confirm_submit"])
def test_every_explicit_confirmation_is_required(sub: Sub, missing: str) -> None:
    done, view = ready_attested(sub)
    with pytest.raises(ConfirmationRequiredError):
        sub.subs.confirm(view.submission_id, request_for(view, **{missing: False}))
    assert sub.subs.view(view.submission_id).state == "awaiting_final_confirmation" and sub.site.posts == []


def test_previous_approvals_and_fill_confirmation_are_not_submission_authorization(sub: Sub) -> None:
    done, view = ready_attested(sub)  # Milestone 7 approval + Milestone 8 confirm_fill both exist now
    assert sub.site.posts == []
    with pytest.raises(ConfirmationRequiredError):  # a bare request authorizes nothing
        sub.subs.confirm(view.submission_id, ConfirmSubmissionRequest())
    assert sub.site.posts == []


def test_confirmation_is_bound_to_this_exact_preview(sub: Sub) -> None:
    done, first = ready_attested(sub)
    second = sub.subs.prepare(done.execution_id)  # a new review supersedes the first
    assert first.preview.binding_digest != second.preview.binding_digest
    assert sub.subs.view(first.submission_id).state == "cancelled"
    with pytest.raises(SubmissionStateError):
        sub.subs.confirm(first.submission_id, request_for(first))
    with pytest.raises(ConfirmationMismatchError):  # another preview's digest cannot authorize this one
        sub.subs.confirm(second.submission_id, request_for(second, binding_digest=first.preview.binding_digest))
    with pytest.raises(ConfirmationMismatchError):
        sub.subs.confirm(second.submission_id, request_for(second, binding_digest=""))
    assert sub.site.posts == []


def test_changed_page_state_invalidates_the_confirmation(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.js("() => document.getElementById('app').insertAdjacentHTML('afterbegin', "
           "'<label for=\"x1\">Extra</label><input id=\"x1\" name=\"x1\" type=\"text\">')")
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "fields_added" in result.reasons and sub.site.posts == []


def test_a_new_required_field_with_an_unchanged_structure_invalidates_the_digest(sub: Sub) -> None:
    done, view = ready_attested(sub)
    # The user "un-types" nothing, but an attested key list that no longer matches reality must not pass.
    other = request_for(view, attested_manual_fields=[])
    with pytest.raises(ManualAttestationRequiredError):
        sub.subs.confirm(view.submission_id, other)
    assert sub.site.posts == []


# ==========================================================================
# One-shot execution
# ==========================================================================


def test_confirmed_submission_clicks_once_and_is_recorded_with_evidence(sub: Sub) -> None:
    done, view = ready_attested(sub)
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "submitted"
    assert result.evidence_type == "confirmation_text" and "thank_you_for_applying" in result.evidence_ref
    assert len(sub.site.posts) == 1  # exactly one native click -> exactly one POST
    assert not {"first_name", "email"} - set(sub.site.posts[0])
    record = sub.repo.get(view.submission_id)
    assert (record.state, record.company, record.job_title) == ("submitted", "Example Co", "QA Engineer")
    assert record.evidence_type == "confirmation_text" and record.attempt_at and record.finished_at
    assert record.application_url == URL and record.manual_attested_count == 1
    assert not result.browser_open  # released after a confirmed submission
    assert sub.hosts_only_greenhouse()


def test_duplicate_callback_is_rejected(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.subs.confirm(view.submission_id, request_for(view))
    with pytest.raises(SubmissionStateError):
        sub.subs.confirm(view.submission_id, request_for(view))
    assert len(sub.site.posts) == 1


def test_double_click_and_concurrent_requests_submit_once(sub: Sub) -> None:
    done, view = ready_attested(sub)
    outcomes: list[object] = []
    barrier = threading.Barrier(4)

    def press() -> None:
        barrier.wait()
        try:
            outcomes.append(sub.subs.confirm(view.submission_id, request_for(view)).state)
        except Exception as error:  # noqa: BLE001 - recorded for the assertion
            outcomes.append(type(error).__name__)

    threads = [threading.Thread(target=press) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    assert sorted(map(str, outcomes)).count("submitted") == 1
    assert all(o in {"submitted", "SubmissionStateError"} for o in outcomes), outcomes
    assert len(sub.site.posts) == 1


def test_an_application_already_submitted_cannot_be_submitted_again(sub: Sub) -> None:
    done, view = ready_attested(sub)
    assert sub.subs.confirm(view.submission_id, request_for(view)).state == "submitted"
    # A brand-new execution of the same application (same approval, new browser) reaches the final step again.
    again = sub.completed()
    with pytest.raises(DuplicateSubmissionError):
        sub.subs.prepare(again.execution_id)
    assert len(sub.site.posts) == 1


def test_a_second_review_cannot_start_while_one_is_in_the_database_as_locked(sub: Sub) -> None:
    done = sub.completed()
    record = SubmissionRecord(
        submission_id="submission_other", execution_id="execution_other", review_id="r", application_key=application_key(URL),
        application_url=URL, company="X", job_title="Y", state="awaiting_final_confirmation",
        created_at=sub.env.clock.now, updated_at=sub.env.clock.now)
    sub.repo.insert(record)
    sub.repo.claim_attempt("submission_other", sub.env.clock.now, 0)  # another process is mid-submission
    with pytest.raises(DuplicateSubmissionError):
        sub.subs.prepare(done.execution_id)
    assert sub.site.posts == []


def test_restart_turns_an_interrupted_attempt_into_unknown_and_never_retries(sub: Sub) -> None:
    now = sub.env.clock.now
    key = application_key(URL)
    sub.repo.insert(SubmissionRecord(submission_id="submission_crash", execution_id="e", review_id="r", application_key=key,
                                     application_url=URL, company="X", job_title="Y", state="awaiting_final_confirmation",
                                     created_at=now, updated_at=now))
    sub.repo.insert(SubmissionRecord(submission_id="submission_idle", execution_id="e", review_id="r", application_key=key,
                                     application_url=URL, company="X", job_title="Y", state="awaiting_final_confirmation",
                                     created_at=now, updated_at=now))
    sub.repo.claim_attempt("submission_crash", now, 0)  # then the process dies before recording an outcome
    restarted = SubmissionRepository(sub.db)  # the next start
    assert restarted.initialize() == 2  # recovery: one attempt became unknown, one unclaimed row was cancelled
    assert restarted.get("submission_crash").state == "submission_unknown"
    assert restarted.get("submission_crash").reason == "process_restart"
    assert restarted.get("submission_idle").state == "cancelled"  # never claimed, so nothing was clicked
    assert restarted.locking_record(key).submission_id == "submission_crash"
    with pytest.raises(DuplicateSubmissionError):  # claiming again is impossible
        restarted.insert(SubmissionRecord(submission_id="s3", execution_id="e", review_id="r", application_key=key,
                                          application_url=URL, company=None, job_title=None,
                                          state="awaiting_final_confirmation", created_at=now, updated_at=now))
        restarted.claim_attempt("s3", now, 0)
    done = sub.completed()
    with pytest.raises(DuplicateSubmissionError):
        ApplicationSubmissionService(sub.env.service, lambda: sub.env.review, restarted,
                                     scanner=m8.fast_scan, clock=sub.env.clock).prepare(done.execution_id)
    assert sub.site.posts == []


def test_a_timeout_or_error_after_the_click_is_unknown_and_never_retried(sub: Sub, monkeypatch) -> None:
    real_click = submit_executor.click_once

    def click_then_time_out(control):
        real_click(control)  # the click really happened
        raise TimeoutError("simulated timeout after the click")

    monkeypatch.setattr(submit_executor, "click_once", click_then_time_out)
    done, view = ready_attested(sub)
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "submission_unknown" and "click_error_or_timeout" in result.reasons
    assert len(sub.site.posts) == 1
    assert sub.repo.get(view.submission_id).state == "submission_unknown"
    with pytest.raises(SubmissionStateError):  # no retry of the same review
        sub.subs.confirm(view.submission_id, request_for(view))
    with pytest.raises((SubmissionStateError, DuplicateSubmissionError)):  # nor a new review
        sub.subs.prepare(done.execution_id)
    assert len(sub.site.posts) == 1


def test_browser_lost_after_the_click_is_unknown(sub: Sub, monkeypatch) -> None:
    def lost(*args, **kwargs):
        raise RuntimeError("browser closed")

    monkeypatch.setattr(outcome_verifier, "find_evidence", lost)
    done, view = ready_attested(sub)
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "submission_unknown" and "browser_lost_after_click" in result.reasons
    assert len(sub.site.posts) == 1


def test_a_worker_timeout_after_the_claim_is_unknown_and_a_late_step_cannot_click(sub: Sub, monkeypatch) -> None:
    done, view = ready_attested(sub)
    sub.subs._call_timeout_s = 0.05  # the caller gives up almost immediately
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state in {"failed_before_submission", "submission_unknown"}
    assert len(sub.site.posts) <= 1
    record = sub.repo.get(view.submission_id)
    assert record.state in {"failed_before_submission", "submission_unknown"} and record.state != "submitted"
    if record.state == "failed_before_submission":  # the late browser step was abandoned and could not click
        assert sub.site.posts == []


@pytest.mark.parametrize("mode,reason", [
    ("nothing", "no_confirmation_evidence"),
    ("text_but_form", "no_confirmation_evidence"),
    ("redirect_away", "unexpected_redirect"),
    ("abort", None),
    ("error500", None),
])
def test_a_click_without_positive_portal_confirmation_is_not_recorded_as_submitted(sub: Sub, mode: str, reason) -> None:
    sub.site.mode = mode
    done, view = ready_attested(sub)
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "submission_unknown" and result.evidence_type is None
    if reason:
        assert reason in result.reasons
    assert sub.repo.get(view.submission_id).state == "submission_unknown"
    assert sub.repo.get(view.submission_id).evidence_type is None
    assert len(sub.site.posts) == 1
    with pytest.raises(SubmissionStateError):
        sub.subs.confirm(view.submission_id, request_for(view))
    assert len(sub.site.posts) == 1


def test_unknown_can_only_be_reconciled_by_the_user(sub: Sub) -> None:
    sub.site.mode = "nothing"
    done, view = ready_attested(sub)
    assert sub.subs.confirm(view.submission_id, request_for(view)).state == "submission_unknown"
    with pytest.raises(ConfirmationRequiredError):
        sub.subs.reconcile(view.submission_id, ReconcileRequest(outcome="submitted", confirm=False))
    assert sub.repo.locking_record(application_key(URL)) is not None
    result = sub.subs.reconcile(view.submission_id, ReconcileRequest(outcome="submitted", confirm=True))
    assert result.state == "submitted" and result.evidence_type == "user_reconciled"
    assert sub.repo.get(view.submission_id).evidence_ref == "user_report"
    with pytest.raises(SubmissionStateError):
        sub.subs.reconcile(view.submission_id, ReconcileRequest(outcome="not_submitted", confirm=True))
    assert len(sub.site.posts) == 1


def test_reconciling_as_not_submitted_frees_the_application_for_a_fresh_full_review(sub: Sub) -> None:
    sub.site.mode = "nothing"
    done, view = ready_attested(sub)
    sub.subs.confirm(view.submission_id, request_for(view))
    assert sub.subs.reconcile(view.submission_id, ReconcileRequest(outcome="not_submitted", confirm=True)).state == "not_submitted"
    assert sub.repo.locking_record(application_key(URL)) is None
    sub.site.mode = "confirm"
    again = sub.completed()  # nothing resumes automatically: a new fill, a new review, a new confirmation
    sub.type_first_name()
    fresh = sub.subs.prepare(again.execution_id)
    assert fresh.state == "awaiting_final_confirmation" and len(sub.site.posts) == 1
    assert sub.subs.confirm(fresh.submission_id, request_for(fresh)).state == "submitted"
    assert len(sub.site.posts) == 2


def test_cancel_before_submission_releases_the_browser_and_nothing_is_sent(sub: Sub) -> None:
    done, view = ready_attested(sub)
    result = sub.subs.cancel(view.submission_id)
    assert result.state == "cancelled" and not result.browser_open and sub.site.posts == []
    assert sub.repo.get(view.submission_id).state == "cancelled"
    with pytest.raises(SubmissionStateError):
        sub.subs.confirm(view.submission_id, request_for(view))


def test_blocked_keeps_the_window_for_handoff_and_a_new_review_reinspects(sub: Sub) -> None:
    done = sub.completed()
    sub.js("() => document.body.insertAdjacentHTML('beforeend', '<input type=\"password\" name=\"secret\">')")
    blocked = sub.subs.prepare(done.execution_id)
    assert blocked.state == "blocked" and blocked.browser_open
    sub.js("() => document.querySelector('input[name=secret]').remove()")  # the user resolves it themselves
    sub.type_first_name()
    fresh = sub.subs.prepare(done.execution_id)
    assert fresh.state == "awaiting_final_confirmation"  # re-inspected from scratch, nothing assumed
    assert sub.site.posts == []


def test_execution_cannot_be_superseded_or_released_while_a_submission_is_in_flight(sub: Sub) -> None:
    done, view = ready_attested(sub)
    op = sub.subs._ops[view.submission_id]
    op.state = "submitting"  # simulate an in-flight click
    with pytest.raises(m8.ExecutionBusyError):
        sub.env.service.cancel(done.execution_id)
    with pytest.raises(m8.ExecutionBusyError):
        sub.env.start()
    with pytest.raises(SubmissionBusyError):
        sub.subs.cancel(view.submission_id)
    op.state = "awaiting_final_confirmation"


# ==========================================================================
# State machine and repository
# ==========================================================================


def test_state_machine_is_explicit() -> None:
    assert TRANSITIONS["submitted"] == frozenset() and TRANSITIONS["blocked"] == frozenset()
    assert TRANSITIONS["submission_unknown"] == {"submitted", "not_submitted"}  # only by user reconciliation
    assert "submitting" in TRANSITIONS["awaiting_final_confirmation"]
    assert "submitting" not in TRANSITIONS["preparing"] and "submitting" not in TRANSITIONS["ready_for_submission"]
    assert TRANSITIONS["submitting"] == {"submitted", "submission_unknown", "blocked", "failed_before_submission"}
    assert not any("submitting" in targets for state, targets in TRANSITIONS.items() if state != "awaiting_final_confirmation")
    assert {"submitted", "submission_unknown", "blocked", "failed_before_submission", "cancelled"} <= TERMINAL_STATES
    assert LOCKING_STATES == ("submitting", "submitted", "submission_unknown")


def test_illegal_transition_raises(sub: Sub) -> None:
    done, view = ready_attested(sub)
    op = sub.subs._ops[view.submission_id]
    with pytest.raises(RuntimeError):
        sub.subs._transition(op, "submitted", "no")


def test_repository_guards(tmp_path: Path) -> None:
    repo = SubmissionRepository(tmp_path / "db.sqlite3")
    repo.initialize()
    assert repo.initialize() == 0  # idempotent
    now = m8.Clock().now
    key = application_key(URL)

    def record(identifier: str, state: str = "awaiting_final_confirmation") -> SubmissionRecord:
        return SubmissionRecord(submission_id=identifier, execution_id="e", review_id="r", application_key=key,
                                application_url=URL, company="C", job_title="T", state=state, created_at=now, updated_at=now)

    with pytest.raises(SubmissionStoreError):
        repo.insert(record("bad", "submitted"))  # cannot be born in a locking state
    repo.insert(record("a"))
    repo.insert(record("b"))
    repo.claim_attempt("a", now, 1)
    with pytest.raises(DuplicateSubmissionError):  # the partial UNIQUE index: one locked row per application
        repo.claim_attempt("b", now, 0)
    with pytest.raises(DuplicateSubmissionError):  # and one record cannot be claimed twice
        repo.claim_attempt("a", now, 0)
    with pytest.raises(SubmissionStoreError):  # submitted needs evidence
        repo.finish_attempt("a", "submitted", now)
    with pytest.raises(SubmissionStoreError):
        repo.update_state("b", "submitting", now)
    with pytest.raises(SubmissionStoreError):  # a locked record cannot be rewritten as blocked
        repo.update_state("a", "blocked", now)
    repo.finish_attempt("a", "submitted", now, evidence_type="confirmation_text", evidence_ref="https://x/y#sig")
    with pytest.raises(SubmissionStoreError):  # finished once
        repo.finish_attempt("a", "submission_unknown", now)
    assert repo.get("a").state == "submitted" and repo.locking_record(key).submission_id == "a"
    assert [r.submission_id for r in repo.list_for_application(key)] == ["a", "b"]
    assert application_key(URL + "?gh_src=abc") == key  # the query string is not part of the identity


# ==========================================================================
# Persistence, privacy and static guarantees
# ==========================================================================


def test_only_safe_fields_are_persisted(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.subs.confirm(view.submission_id, request_for(view))
    with sqlite3.connect(sub.db) as connection:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(application_submissions)")]
    assert columns == ["submission_id", "execution_id", "review_id", "application_key", "application_url", "company",
                       "job_title", "state", "created_at", "updated_at", "attempt_at", "finished_at", "evidence_type",
                       "evidence_ref", "reason", "verified_filled_count", "manual_attested_count"]
    dump = db_dump(sub.db)
    assert not any(secret in dump for secret in SECRETS + ["Alex", "authenticity_token", "<html", "password"])
    assert "gh_src" not in dump


def test_blocked_and_failed_outcomes_are_persisted_distinctly(sub: Sub) -> None:
    done = sub.completed()
    sub.js("() => document.getElementById('submit_btn').remove()")
    blocked = sub.subs.prepare(done.execution_id)
    record = sub.repo.get(blocked.submission_id)
    assert record.state == "blocked" and record.reason == "submit_control_missing"
    sub.env.service.cancel(done.execution_id)
    assert sub.repo.locking_record(application_key(URL)) is None  # blocked never locks the application


def test_the_receiver_saw_only_the_greenhouse_host_and_nothing_was_sent_elsewhere(sub: Sub) -> None:
    done, view = ready_attested(sub)
    sub.subs.confirm(view.submission_id, request_for(view))
    assert sub.site.hosts <= {GH, "www.google.com"}, sub.site.hosts


def _sources() -> dict[str, ast.AST]:
    return {path.name: ast.parse(path.read_text(encoding="utf-8")) for path in PACKAGE.glob("*.py")}


def test_package_makes_exactly_one_click_and_no_other_page_action() -> None:
    clicks: list[str] = []
    forbidden = {"press", "type", "fill", "check", "uncheck", "select_option", "set_input_files", "dispatch_event",
                 "evaluate", "evaluate_handle", "goto", "reload", "keyboard", "mouse", "dblclick", "tap", "submit",
                 "request_submit", "requestSubmit", "hover", "focus", "drag_to", "set_content", "add_script_tag",
                 "expose_function", "screenshot", "pdf", "content", "route", "fetch", "request",
                 "storage_state", "cookies", "add_cookies"}
    for name, tree in _sources().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in forbidden, f"{name}: forbidden attribute {node.attr}"
                if node.attr == "click" and isinstance(getattr(node, "ctx", None), ast.Load):
                    clicks.append(name)
    assert clicks == ["submit_executor.py"], clicks


def test_package_has_no_logging_network_files_threads_or_unsafe_storage() -> None:
    banned_modules = {"logging", "requests", "httpx", "urllib.request", "socket", "aiohttp", "http.client", "smtplib",
                      "subprocess", "shutil", "tempfile", "pickle"}
    for name, tree in _sources().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert not {a.name for a in node.names} & banned_modules, name
            if isinstance(node, ast.ImportFrom):
                assert (node.module or "") not in banned_modules, name
                if node.module == "threading":
                    assert not {a.name for a in node.names} & {"Thread", "Timer"}, name
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"open", "eval", "exec"}, f"{name}: {node.func.id}"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {"write_text", "write_bytes", "Thread", "Timer", "create_task", "start"}, name
            if isinstance(node, ast.Import) and any(a.name == "sqlite3" for a in node.names):
                assert name == "repository.py", f"sqlite3 only in the repository, not {name}"


def test_nothing_runs_at_startup_or_in_the_background(tmp_path: Path, monkeypatch) -> None:
    assert not main_module.app.router.on_startup and not main_module.app.router.on_shutdown
    launched: list[str] = []
    monkeypatch.setattr(m8.BrowserSession, "__enter__", lambda self: launched.append("browser"))
    before = {t.name for t in threading.enumerate()}
    service = ApplicationSubmissionService(
        m8.ApplicationExecutionService(lambda: None, lambda: None), lambda: None, SubmissionRepository(tmp_path / "s.db"))
    assert launched == [] and {t.name for t in threading.enumerate()} == before
    service.shutdown()


# ==========================================================================
# HTTP and HTML flow
# ==========================================================================


def test_http_flow_with_plain_forms_and_json(sub: Sub, monkeypatch) -> None:
    monkeypatch.setattr(main_module, "mapping_review_service", sub.env.review)
    monkeypatch.setattr(main_module, "application_execution_service", sub.env.service)
    monkeypatch.setattr(main_module, "application_submission_service", sub.subs)
    client = TestClient(main_module.app)
    html = {"accept": "text/html"}
    assert client.get("/submissions/new", headers=html).status_code == 200
    done = sub.completed()
    exec_page = client.get(f"/executions/{done.execution_id}", headers=html)
    assert "Prepare the final submission review" in exec_page.text and "prepare-submission" in exec_page.text
    sub.type_first_name()

    created = client.post("/submissions", data={"execution_id": done.execution_id}, follow_redirects=False)
    assert created.status_code == 303
    location = created.headers["location"]
    submission_id = location.rsplit("/", 1)[1]
    review = client.get(location, headers=html)
    assert review.status_code == 200
    for text in ("Exactly what will be submitted", "Example Co", "QA Engineer", "Submit application to Example Co",
                 "I completed", "Submitting is irreversible"):
        assert text in review.text
    assert sub.site.posts == []
    digest = sub.subs.view(submission_id).preview.binding_digest
    key = sub.subs.view(submission_id).preview.unresolved_required[0].attest_key

    # A POST without the confirmations is refused with an explanation; nothing is sent.
    refused = client.post(f"/submissions/{submission_id}/confirm", data={"binding_digest": digest}, headers=html)
    assert refused.status_code == 409 and "explicit confirmations" in refused.text and sub.site.posts == []
    api_refused = client.post(f"/submissions/{submission_id}/confirm", json={"binding_digest": digest})
    assert api_refused.status_code == 409 and sub.site.posts == []
    assert client.post(f"/submissions/{submission_id}/confirm", content="{not json",
                       headers={"content-type": "application/json"}).status_code == 422
    assert client.post(f"/submissions/{submission_id}/confirm", data={}, headers={"origin": "https://evil.example"}
                       ).status_code == 403
    assert client.post(f"/submissions/{submission_id}/confirm", data={"binding_digest": "x", "confirm_submit": "yes",
                                                                      "confirm_reviewed": "yes", "confirm_target_correct": "yes",
                                                                      "attested_manual_fields": [key]}).status_code == 409
    assert client.get("/submissions/submission_nope").status_code == 404

    confirmed = client.post(f"/submissions/{submission_id}/confirm", follow_redirects=False,
                            data={"binding_digest": digest, "confirm_reviewed": "yes", "confirm_target_correct": "yes",
                                  "confirm_submit": "yes", "attested_manual_fields": [key]})
    assert confirmed.status_code == 303 and len(sub.site.posts) == 1
    final = client.get(f"/submissions/{submission_id}", headers=html)
    assert "submitted" in final.text and "confirmation_text" in final.text
    again = client.post(f"/submissions/{submission_id}/confirm", json={
        "binding_digest": digest, "confirm_reviewed": True, "confirm_target_correct": True, "confirm_submit": True,
        "attested_manual_fields": [key]})
    assert again.status_code == 409 and len(sub.site.posts) == 1
    assert client.get(f"/submissions/{submission_id}").json()["state"] == "submitted"
    assert client.post("/submissions", json={}).status_code == 422
    assert client.get(f"/executions/{done.execution_id}").status_code == 200  # M8 route still works


# --------------------------------------------------------------------------


def _only_greenhouse(self: Sub) -> bool:
    return self.site.hosts <= {GH, "www.google.com"}


Sub.hosts_only_greenhouse = _only_greenhouse  # small helper kept next to its single use


def test_a_change_only_the_binding_digest_covers_invalidates_the_confirmation(sub: Sub) -> None:
    done, view = ready_attested(sub)
    # Another allowed control name: the structure and fingerprint are identical, only the bound control differs.
    sub.js("() => { document.getElementById('submit_btn').textContent = 'Submit'; }")
    result = sub.subs.confirm(view.submission_id, request_for(view))
    assert result.state == "blocked" and "page_changed_since_review" in result.reasons
    assert sub.site.posts == []


def test_importing_or_constructing_has_no_database_side_effect_and_lifespan_initializes(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "nested" / "lifecycle.sqlite3"
    repo = SubmissionRepository(path)
    assert not path.exists() and not path.parent.exists()  # the constructor does nothing
    # Seed an interrupted attempt in a scratch database, then start the app: only the lifespan recovers it.
    seeded = SubmissionRepository(tmp_path / "seed.sqlite3")
    seeded.initialize()
    now = m8.Clock().now
    seeded.insert(SubmissionRecord(submission_id="s1", execution_id="e", review_id="r", application_key="k",
                                   application_url=URL, company=None, job_title=None,
                                   state="awaiting_final_confirmation", created_at=now, updated_at=now))
    seeded.claim_attempt("s1", now, 0)
    monkeypatch.setattr(main_module, "submission_repository", seeded)
    # Milestone 10: keep the lifespan's tracking initialization away from the real data/ file as well.
    monkeypatch.setattr(main_module, "tracking_repository", TrackingRepository(tmp_path / "seed.sqlite3"))
    assert seeded.get("s1").state == "submitting"  # nothing recovered it merely by importing or constructing
    with TestClient(main_module.app):  # entering the context runs the lifespan startup
        assert seeded.get("s1").state == "submission_unknown"
    monkeypatch.setattr(main_module, "submission_repository", repo)
    with TestClient(main_module.app):
        assert path.exists()  # the schema appears only at startup
