"""Milestone 5: transient, read-only Greenhouse form discovery.

Every browser test loads synthetic HTML as a local ``data:`` page in real
Chromium; no external network access is used.
"""

from __future__ import annotations

from pathlib import Path
import re
import time
from urllib.parse import quote

from fastapi.testclient import TestClient
import pytest

import app.main as main_module
from app.browser.browser_session import BrowserSession
from app.form_discovery.builder import build_report, new_discovery_id
from app.form_discovery.dom_scan import PRE_SCAN_WAIT_MS, scan_page
from app.form_discovery.models import DiscoveryReport, RawControl, RawLabelCandidate, RawPageScan
from app.form_discovery.service import DiscoveryInProgressError

FIXTURE = Path(__file__).parent / "fixtures" / "form_discovery" / "application_form.html"
REQUESTED = "https://job-boards.greenhouse.io/example/jobs/1"


def data_url(html: str) -> str:
    return "data:text/html;charset=utf-8," + quote(html)


@pytest.fixture(scope="module")
def session():
    with BrowserSession() as browser:
        yield browser


def fast_scan(page):
    return scan_page(page, wait_ms=0)


def discover(session: BrowserSession, html: str) -> DiscoveryReport:
    scan = session.inspect_page(data_url(html), fast_scan)  # static fixtures need no pre-scan wait
    return build_report(scan, discovery_id=new_discovery_id(), requested_url=data_url(html))


def by_name(report: DiscoveryReport, name: str):
    return next(field for field in report.fields if field.name == name)


def codes(field) -> set[str]:
    return {issue.code for issue in field.issues}


@pytest.fixture(scope="module")
def fixture_report(session) -> DiscoveryReport:
    return discover(session, FIXTURE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Supported controls (tests 1-8)
# ---------------------------------------------------------------------------


def test_text_input_discovery(fixture_report) -> None:
    field = by_name(fixture_report, "first_name")
    assert (field.control_type, field.label, field.label_source) == ("text", "First Name", "label_for")
    assert (field.required, field.required_evidence) == ("required", "aria_required")
    assert field.discovery_status == "supported"


def test_email_and_telephone_discovery(fixture_report) -> None:
    email, phone = by_name(fixture_report, "email"), by_name(fixture_report, "phone")
    assert (email.control_type, email.required, email.required_evidence) == ("email", "required", "required_attribute")
    assert (phone.control_type, phone.label, phone.required) == ("tel", "Phone (optional)", "optional")
    assert phone.required_evidence == "optional_label"
    assert by_name(fixture_report, "website").control_type == "url"


def test_textarea_discovery(fixture_report) -> None:
    field = by_name(fixture_report, "cover_letter")
    assert (field.control_type, field.label) == ("textarea", "Cover Letter")
    assert (field.required, field.required_evidence) == ("optional", "aria_required_false")


def test_select_and_option_discovery(fixture_report) -> None:
    field = by_name(fixture_report, "country")
    assert (field.control_type, field.required, field.discovery_status) == ("select", "required", "supported")
    assert [(o.label, o.is_placeholder, o.disabled) for o in field.options] == [
        ("Select...", True, False), ("India", False, False), ("Canada", False, True)
    ]


def test_checkbox_discovery(fixture_report) -> None:
    group = by_name(fixture_report, "arrangement")
    assert (group.control_type, group.label, group.label_source) == (
        "checkbox_group", "Preferred work arrangements", "fieldset_legend")
    assert [option.label for option in group.options] == ["Remote", "Hybrid"]
    consent = by_name(fixture_report, "privacy_consent")
    assert (consent.control_type, consent.label, consent.required) == (
        "checkbox", "I agree to the privacy notice", "required")


def test_radio_group_discovery(fixture_report) -> None:
    group = by_name(fixture_report, "work_auth")
    assert group.control_type == "radio_group"
    assert group.label == "Are you legally authorized to work in this country?"
    assert [option.label for option in group.options] == ["Yes", "No"]
    assert group.required == "required"
    assert len([field for field in fixture_report.fields if field.name == "work_auth"]) == 1


def test_file_input_discovery_without_upload(fixture_report) -> None:
    field = by_name(fixture_report, "resume")
    assert (field.control_type, field.label, field.required, field.accept) == (
        "file", "Resume/CV", "required", ".pdf,.docx")


def test_required_optional_and_visual_marker_states(fixture_report) -> None:
    last_name = by_name(fixture_report, "last_name")
    assert (last_name.label, last_name.required, last_name.required_evidence) == (
        "Last Name", "visually_indicated", "visual_marker")
    assert "required_visually_indicated" in codes(last_name)
    assert by_name(fixture_report, "first_name").required == "required"  # aria + asterisk -> aria wins


def test_unknown_required_state_is_explicit(fixture_report) -> None:
    website = by_name(fixture_report, "website")
    assert (website.required, website.required_evidence) == ("unknown", "none")
    assert "required_state_unknown" in codes(website)


def test_hidden_inputs_and_buttons_are_informational(fixture_report) -> None:
    hidden = by_name(fixture_report, "authenticity_token")
    assert (hidden.control_type, hidden.discovery_status, hidden.visible) == ("hidden", "informational", False)
    button = next(field for field in fixture_report.fields if field.control_type == "button")
    assert (button.label, button.label_source, button.html_type) == ("Submit application", "content", "submit")
    assert button.discovery_status == "informational"


def test_fixture_report_summary_and_status(fixture_report) -> None:
    assert fixture_report.discovery_status == "partial"  # visual-only and unknown required states remain
    assert fixture_report.page_title == "Synthetic Application Form"
    assert fixture_report.summary.model_dump() == {"supported": 11, "ambiguous": 0, "unsupported": 0, "informational": 2, "restricted": 0}
    assert [field.sequence for field in fixture_report.fields] == list(range(1, 14))


# ---------------------------------------------------------------------------
# Labels, visibility, unsupported and malformed markup (tests 10-14)
# ---------------------------------------------------------------------------


def test_missing_and_placeholder_only_labels(session) -> None:
    report = discover(session, "<form><input name='mystery' type='text'>"
                               "<input name='city' type='text' placeholder='Your city'></form>")
    mystery, city = by_name(report, "mystery"), by_name(report, "city")
    assert (mystery.label, mystery.label_source, mystery.discovery_status) == (None, "none", "ambiguous")
    assert "missing_label" in codes(mystery)
    assert (city.label, city.label_source, city.discovery_status) == ("Your city", "placeholder", "ambiguous")
    assert "weak_label_source" in codes(city)


def test_duplicate_labels_are_ambiguous(session) -> None:
    report = discover(session, "<form><label for='a'>Name</label><input id='a' name='a'>"
                               "<label for='b'>name</label><input id='b' name='b'></form>")
    for name in ("a", "b"):
        assert "duplicate_label" in codes(by_name(report, name))
        assert by_name(report, name).discovery_status == "ambiguous"


def test_hidden_and_disabled_fields(session) -> None:
    report = discover(session, "<form><label for='h'>Hidden</label><input id='h' name='h' style='display:none'>"
                               "<label for='d'>Disabled</label><input id='d' name='d' disabled>"
                               "<fieldset disabled><label for='f'>In disabled set</label><input id='f' name='f'></fieldset></form>")
    hidden, disabled, in_set = by_name(report, "h"), by_name(report, "d"), by_name(report, "f")
    assert (hidden.visible, "not_visible" in codes(hidden), hidden.discovery_status) == (False, True, "ambiguous")
    assert (disabled.disabled, "disabled" in codes(disabled)) == (True, True)
    assert in_set.disabled is True


def test_unsupported_and_custom_controls(session) -> None:
    report = discover(session, "<form><label for='dob'>Date</label><input id='dob' name='dob' type='date'>"
                               "<label for='n'>Years</label><input id='n' name='n' type='number'>"
                               "<label for='c'>Location</label><input id='c' name='c' role='combobox'>"
                               "<div role='listbox' aria-label='Skills'></div>"
                               "<div contenteditable='true' aria-label='Notes'></div></form>")
    assert [(f.control_type, f.discovery_status) for f in report.fields] == [
        ("unsupported", "unsupported"), ("unsupported", "unsupported"), ("combobox", "unsupported"),
        ("unsupported", "unsupported"), ("unsupported", "unsupported"),
    ]
    assert "unsupported_control_type" in codes(by_name(report, "dob"))
    assert "options_not_accessible" in codes(by_name(report, "c"))
    assert {"custom_control"} <= codes(report.fields[3])
    assert report.fields[4].label == "Notes"


def test_malformed_markup_is_reported_not_guessed(session) -> None:
    report = discover(session, "<form><label for='missing-id'>Broken<input id='y' name='y' type='text'>"
                               "<select name='s'></form><input type='radio' value='x'>")
    assert "missing_label" in codes(by_name(report, "y"))
    assert "no_options" in codes(by_name(report, "s"))
    unnamed = next(field for field in report.fields if field.control_type == "radio_group")
    assert "unnamed_radio" in codes(unnamed) and unnamed.discovery_status == "ambiguous"
    assert report.discovery_status == "partial"


def test_page_helpers_and_grouped_file_labels(session) -> None:
    """Synthetic versions of structures observed on the live Greenhouse page."""
    report = discover(session, """<form>
      <label id='q1-label' for='q1'>How did you hear about us?*</label>
      <div><input id='q1' role='combobox' aria-labelledby='q1-label' aria-required='true'>
        <input required tabindex='-1' aria-hidden='true' style='opacity:0;position:absolute'></div>
      <div role='group' aria-labelledby='upload-label-resume'>
        <div id='upload-label-resume'>Resume/CV*</div>
        <label for='resume'>Attach</label><input id='resume' type='file'>
      </div>
      <div role='group' aria-labelledby='upload-label-cover'>
        <div id='upload-label-cover'>Cover Letter</div>
        <label for='cover'>Attach</label><input id='cover' type='file'>
      </div>
    </form>
    <textarea id='g-recaptcha-response' name='g-recaptcha-response' style='display:none'></textarea>""")

    combobox, helper, resume, cover, captcha = report.fields
    assert (combobox.control_type, combobox.label, combobox.required) == ("combobox", "How did you hear about us?", "required")
    assert (helper.discovery_status, codes(helper)) == ("informational", {"aria_hidden_helper"})
    assert (resume.label, resume.label_source, resume.required) == ("Resume/CV", "aria_labelledby", "visually_indicated")
    assert cover.label == "Cover Letter"
    assert "duplicate_label" not in codes(resume) | codes(cover)
    assert (captcha.discovery_status, codes(captcha)) == ("informational", {"captcha_response_field"})
    assert report.summary.model_dump() == {"supported": 2, "ambiguous": 0, "unsupported": 1, "informational": 2, "restricted": 0}


def test_page_without_controls_fails_explicitly(session) -> None:
    report = discover(session, "<main><h1>This job is no longer accepting applications</h1></main>")
    assert report.discovery_status == "failed"
    assert {issue.code for issue in report.issues} == {"no_form_controls"}


def test_controls_outside_forms_and_multiple_forms_warn(session) -> None:
    outside = discover(session, "<label for='q'>Question</label><input id='q' name='q' required>")
    assert {issue.code for issue in outside.issues} == {"no_form_element"}
    multiple = discover(session, "<form><label for='a'>A</label><input id='a' name='a' required></form>"
                                 "<form><label for='b'>B</label><input id='b' name='b' required></form>")
    assert "multiple_forms" in {issue.code for issue in multiple.issues}
    assert [field.form_index for field in multiple.fields] == [0, 1]


# ---------------------------------------------------------------------------
# Gates and handoffs (test 18)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("html", "code"), [
    ("<form><label for='p'>Password</label><input id='p' name='p' type='password'></form>", "password_field"),
    ("<form><label for='o'>Code</label><input id='o' name='code' autocomplete='one-time-code'></form>", "otp_field"),
    ("<form><label for='v'>Verification code</label><input id='v' name='verification_code'></form>", "otp_field"),
    ("<form><label for='a'>A</label><input id='a' name='a'></form>"
     "<iframe src='about:blank#recaptcha/api2/bframe' style='width:300px;height:400px'></iframe>", "captcha_challenge"),
    ("<form><label for='a'>A</label><input id='a' name='a'></form>"
     "<iframe src='about:blank#hcaptcha' style='width:300px;height:80px'></iframe>", "captcha_challenge"),
])
def test_access_gates_block_discovery(session, html: str, code: str) -> None:
    report = discover(session, html)
    assert report.discovery_status == "blocked"
    assert report.fields == []
    assert code in {issue.code for issue in report.issues if issue.severity == "blocking"}


def test_invisible_captcha_is_a_warning_not_a_gate(session) -> None:
    report = discover(session, "<form><label for='a'>A</label><input id='a' name='a' required></form>"
                               "<div class='grecaptcha-badge'><iframe src='about:blank#recaptcha/api2/anchor?size=invisible'"
                               " style='width:256px;height:60px'></iframe></div>")
    assert report.discovery_status == "partial"
    assert [issue.code for issue in report.issues] == ["captcha_present_invisible"]
    assert len(report.fields) == 1


def _scan(final_url: str) -> RawPageScan:
    control = RawControl(index=0, tag="input", type="text", name="a", form_index=0,
                         label_candidates=[RawLabelCandidate(source="label_for", text="A")], required_attribute=True)
    return RawPageScan(title="t", final_url=final_url, form_count=1, controls=[control])


@pytest.mark.parametrize(("final_url", "code"), [
    ("https://job-boards.greenhouse.io/users/sign_in", "login_required"),
    ("https://accounts.example.com/oauth/start", "login_required"),
    ("https://evil.example.com/jobs/1", "unexpected_redirect"),
])
def test_login_and_redirect_handoffs(final_url: str, code: str) -> None:
    report = build_report(_scan(final_url), discovery_id=new_discovery_id(), requested_url=REQUESTED)
    assert report.discovery_status == "blocked" and report.fields == []
    assert code in {issue.code for issue in report.issues}


def test_same_host_application_page_is_not_a_gate() -> None:
    report = build_report(_scan(REQUESTED + "?gh_src=abc"), discovery_id=new_discovery_id(), requested_url=REQUESTED)
    assert report.discovery_status == "complete"


# ---------------------------------------------------------------------------
# Read-only, sensitive-data and identifier guarantees (tests 15-16)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Bounded pre-scan wait (approved 2026-11-09)
# ---------------------------------------------------------------------------


class _FakePage:
    """Records the order of page calls without a browser."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def wait_for_load_state(self, state: str) -> None:
        self.calls.append(("load", state))

    def wait_for_timeout(self, ms: int) -> None:
        self.calls.append(("timeout", ms))

    def evaluate(self, script: str) -> dict:
        self.calls.append(("evaluate",))
        return {"title": "t", "final_url": "https://x.example/", "form_count": 0, "controls": [],
                "captcha_indicators": [], "other_iframe_count": 0}


def test_pre_scan_wait_is_capped_at_two_seconds_and_precedes_the_scan() -> None:
    assert PRE_SCAN_WAIT_MS == 2_000
    page = _FakePage()
    scan_page(page)
    assert page.calls == [("load", "load"), ("timeout", 2_000), ("evaluate",)]


@pytest.mark.parametrize(("requested", "expected"), [(60_000, 2_000), (2_001, 2_000), (500, 500)])
def test_pre_scan_wait_can_be_shortened_but_never_lengthened(requested: int, expected: int) -> None:
    page = _FakePage()
    scan_page(page, wait_ms=requested)
    assert ("timeout", expected) in page.calls
    assert max(call[1] for call in page.calls if call[0] == "timeout") <= 2_000


@pytest.mark.parametrize("requested", [0, -5])
def test_pre_scan_wait_can_be_skipped(requested: int) -> None:
    page = _FakePage()
    scan_page(page, wait_ms=requested)
    assert [call[0] for call in page.calls] == ["load", "evaluate"]


LATE_BADGE_HTML = """<form><label for='a'>Name</label><input id='a' name='a' type='text' required></form>
<script>setTimeout(() => { const d = document.createElement('div'); d.className = 'grecaptcha-badge';
document.body.appendChild(d); }, 1000);</script>"""

LATE_CHALLENGE_HTML = """<form><label for='a'>Name</label><input id='a' name='a' type='text' required></form>
<script>setTimeout(() => { const f = document.createElement('iframe');
f.src = 'about:blank#recaptcha/api2/bframe'; f.style.width = '300px'; f.style.height = '400px';
document.body.appendChild(f); }, 1000);</script>"""


def test_wait_lets_a_late_invisible_captcha_surface_as_a_warning(session) -> None:
    html = LATE_BADGE_HTML
    without_wait = build_report(session.inspect_page(data_url(html), fast_scan),
                                discovery_id=new_discovery_id(), requested_url=REQUESTED)
    with_wait = build_report(session.inspect_page(data_url(html), scan_page),
                             discovery_id=new_discovery_id(), requested_url=REQUESTED)
    assert [issue.code for issue in without_wait.issues] == []  # why the wait exists
    assert [(issue.code, issue.severity) for issue in with_wait.issues] == [("captcha_present_invisible", "warning")]
    assert with_wait.discovery_status == "partial" and len(with_wait.fields) == 1


def test_wait_lets_a_late_visible_captcha_block_discovery(session) -> None:
    report = build_report(session.inspect_page(data_url(LATE_CHALLENGE_HTML), scan_page),
                          discovery_id=new_discovery_id(), requested_url=REQUESTED)
    assert report.discovery_status == "blocked" and report.fields == []
    assert [(issue.code, issue.severity) for issue in report.issues] == [("captcha_challenge", "blocking")]


INTERACTION_PROBE_HTML = """<body style='height:5000px'>
<form id='f'><label for='a'>Name</label><input id='a' name='a' type='text' value='keep'>
<input type='submit' value='Send'></form>
<script>
window.__events = [];
for (const type of ['focus','blur','click','keydown','keyup','input','change','submit','scroll','mousedown'])
  window.addEventListener(type, () => window.__events.push(type), true);
</script></body>"""


def test_pre_scan_wait_is_bounded_and_does_not_interact(session) -> None:
    def inspect(page):
        before = time.monotonic()
        scan = scan_page(page)
        elapsed = time.monotonic() - before
        state = page.evaluate("""() => ({events: window.__events, scroll: window.scrollY,
            active: document.activeElement && document.activeElement.tagName})""")
        return scan, elapsed, state

    scan, elapsed, state = session.inspect_page(data_url(INTERACTION_PROBE_HTML), inspect)
    assert 1.9 <= elapsed <= 3.5  # 2 s wait plus scan overhead; far below any unbounded wait
    assert state == {"events": [], "scroll": 0, "active": "BODY"}
    assert len(scan.controls) == 2


# ---------------------------------------------------------------------------
# Controls that stay unsupported (approved 2026-11-09)
# ---------------------------------------------------------------------------


def test_comboboxes_and_date_year_inputs_stay_unsupported(session) -> None:
    report = discover(session, """<form>
      <div id='cl'>Country</div><input role='combobox' aria-labelledby='cl' aria-required='true'>
      <input type='number' aria-label='Start date year' min='1950' max='2100'>
    </form>""")
    combobox, year = report.fields
    assert (combobox.control_type, combobox.discovery_status, combobox.options) == ("combobox", "unsupported", [])
    assert "options_not_accessible" in codes(combobox)
    assert (year.label, year.control_type, year.discovery_status) == ("Start date year", "unsupported", "unsupported")
    assert "unsupported_control_type" in codes(year)
    assert report.summary.supported == 0 and report.summary.unsupported == 2


def test_discovery_is_read_only_and_never_submits(session) -> None:
    def inspect(page):
        scan = scan_page(page)
        state = page.evaluate("""() => ({
            events: window.__events,
            url: location.href,
            first: document.getElementById('first_name').value,
            cover: document.getElementById('cover_letter').value,
            checked: Array.from(document.querySelectorAll('input[type=radio],input[type=checkbox]')).some(e => e.checked),
            files: document.getElementById('resume').files.length,
        })""")
        return scan, state

    html = FIXTURE.read_text(encoding="utf-8")
    scan, state = session.inspect_page(data_url(html), inspect)
    assert state["events"] == []
    assert state["url"] == data_url(html)
    assert (state["first"], state["cover"], state["checked"], state["files"]) == (
        "prefilled-user-value", "prefilled-textarea-value", False, 0)
    assert scan.final_url == data_url(html)


def test_report_contains_no_control_or_hidden_values(fixture_report) -> None:
    # The data: URL itself embeds the fixture HTML, so URLs are excluded here.
    serialized = fixture_report.model_dump_json(exclude={"requested_url", "final_url"})
    for secret in ("SECRET_TOKEN_123", "prefilled-user-value", "prefilled-textarea-value"):
        assert secret not in serialized


CREDENTIAL_HTML = """<form>
  <label for='fn'>First Name</label><input id='fn' name='first_name' type='text' required>
  <label for='pw'>Website Password (if applicable)</label>
  <input id='pw' name='question_pw' type='text' value='TYPED_SECRET_PW_987'>
</form>"""


def test_password_labelled_text_field_is_sensitive_and_restricted(session) -> None:
    report = discover(session, CREDENTIAL_HTML)
    field = by_name(report, "question_pw")
    # Not a password-type input, so it is not a page gate, but it is explicitly restricted.
    assert field.control_type == "text"
    assert field.sensitive is True
    assert field.discovery_status == "restricted"
    assert "credential_field" in codes(field)
    assert report.discovery_status == "partial"
    assert report.summary.model_dump() == {"supported": 1, "ambiguous": 0, "unsupported": 0, "informational": 0, "restricted": 1}
    other = by_name(report, "first_name")
    assert other.sensitive is False and other.discovery_status == "supported"


def test_credential_field_value_is_never_read_or_reported(session) -> None:
    report = discover(session, CREDENTIAL_HTML)
    assert "TYPED_SECRET_PW_987" not in report.model_dump_json(exclude={"requested_url", "final_url"})


@pytest.mark.parametrize(("label", "name", "element_id"), [
    ("Website Password (if applicable)", "q1", "q1"),
    ("Account passcode", None, None),
    ("Enter your passphrase", None, None),
    ("Site access", "user_password", None),   # evidence in the name only
    ("Site access", None, "loginPassword"),   # evidence in the id only
])
def test_credential_detection_is_deterministic_and_fails_closed(label, name, element_id) -> None:
    control = RawControl(index=0, tag="input", type="text", name=name, element_id=element_id, form_index=0,
                         label_candidates=[RawLabelCandidate(source="label_for", text=label)])
    scan = RawPageScan(title="t", final_url=REQUESTED, form_count=1, controls=[control])
    field = build_report(scan, discovery_id=new_discovery_id(), requested_url=REQUESTED).fields[0]
    assert (field.sensitive, field.discovery_status) == (True, "restricted")


def test_ordinary_fields_and_helpers_are_not_marked_sensitive() -> None:
    plain = RawControl(index=0, tag="input", type="text", name="first_name", form_index=0,
                       label_candidates=[RawLabelCandidate(source="label_for", text="Passport country")])
    helper = RawControl(index=1, tag="input", type="text", name="password_helper", form_index=0, aria_hidden=True,
                        tabindex="-1")
    scan = RawPageScan(title="t", final_url=REQUESTED, form_count=1, controls=[plain, helper])
    fields = build_report(scan, discovery_id=new_discovery_id(), requested_url=REQUESTED).fields
    assert [(f.sensitive, f.discovery_status) for f in fields] == [(False, "supported"), (False, "informational")]


def test_identifiers_are_unique_and_follow_the_approved_format(session) -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    first, second = discover(session, html), discover(session, html)
    assert re.fullmatch(r"discovery_[0-9a-f]{32}", first.discovery_id)
    assert first.discovery_id != second.discovery_id
    for report in (first, second):
        ids = [field.field_id for field in report.fields]
        assert len(ids) == len(set(ids))
        assert all(field.field_id == f"field_{report.discovery_id}_{field.sequence}" for field in report.fields)
    # Repeatable: identical structure apart from identifiers and timestamps.
    strip = lambda r: [f.model_dump(exclude={"field_id"}) for f in r.fields]  # noqa: E731
    assert strip(first) == strip(second)


def test_read_only_discovery_modules_do_not_touch_candidate_data_or_storage() -> None:
    package = Path(main_module.__file__).parent / "form_discovery"
    # M15 execution in the existing browser is checked separately by
    # test_workday_static_safety. The original scanner/builder stay read-only.
    execution_modules = {"browser_service.py", "workday_fill.py", "workday_widgets.py"}
    source = "\n".join(path.read_text(encoding="utf-8") for path in package.glob("*.py")
                       if path.name not in execution_modules)
    for forbidden in ("candidate_profile", "sqlite3", "open(", "write_text", "screenshot", ".fill(", ".click(",
                      ".type(", ".check(", "set_input_files", ".submit(", "logging"):
        assert forbidden not in source, forbidden


# ---------------------------------------------------------------------------
# Browser resource cleanup and error handling (test 17)
# ---------------------------------------------------------------------------


def test_inspect_page_closes_page_when_inspector_fails(session) -> None:
    captured = []

    def failing(page):
        captured.append(page)
        raise RuntimeError("inspector failed")

    with pytest.raises(RuntimeError, match="inspector failed"):
        session.inspect_page(data_url("<p>x</p>"), failing)
    assert captured[0].is_closed()


# ---------------------------------------------------------------------------
# API trigger
# ---------------------------------------------------------------------------


def test_api_runs_one_transient_discovery(monkeypatch, fixture_report) -> None:
    class FakeService:
        def discover(self, url: str) -> DiscoveryReport:
            assert url == REQUESTED
            return fixture_report

    monkeypatch.setattr(main_module, "form_discovery_service", FakeService())
    client = TestClient(main_module.app)

    response = client.post("/form-discoveries", json={"application_url": REQUESTED})
    assert response.status_code == 200
    assert response.json()["discovery_id"] == fixture_report.discovery_id
    assert client.get(f"/form-discoveries/{fixture_report.discovery_id}").status_code in {404, 405}


@pytest.mark.parametrize("url", ["https://jobs.lever.co/x/1", "ftp://boards.greenhouse.io/x", "not a url",
                                 "https://greenhouse.io.evil.example/jobs/1"])
def test_api_rejects_non_greenhouse_urls(url: str) -> None:
    response = TestClient(main_module.app).post("/form-discoveries", json={"application_url": url})
    assert response.status_code == 422


def test_api_refuses_concurrent_discovery(monkeypatch) -> None:
    class BusyService:
        def discover(self, url: str) -> DiscoveryReport:
            raise DiscoveryInProgressError("busy")

    monkeypatch.setattr(main_module, "form_discovery_service", BusyService())
    response = TestClient(main_module.app).post("/form-discoveries", json={"application_url": REQUESTED})
    assert response.status_code == 409
