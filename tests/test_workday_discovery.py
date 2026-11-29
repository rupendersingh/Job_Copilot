"""M13 local synthetic browser, gate, privacy and session boundary checks."""

from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.browser.browser_session import BrowserSession
from app.form_discovery.browser_service import DiscoveryBrowserError, DiscoveryBrowserService
from app.form_discovery.builder import build_report
from app.form_discovery.current_page import (
    DiscoveryBrowserRequest, inspect_current_page, provider_for_url, scan_workday_page,
)
from app.form_discovery.dom_scan import scan_page
from app.form_discovery.routes import build_router
from app.form_discovery.service import DiscoveryInProgressError

FIXTURES = Path(__file__).parent / "fixtures" / "workday"
URL = "https://example.wd3.myworkdayjobs.com/en-US/jobs/job/example"


@pytest.fixture
def page():
    with BrowserSession() as session:
        page = session.open_interactive_page("about:blank")
        yield page


def load(page, html):
    # Intercept locally: no request to an employer site is made.
    page.route("https://example.wd3.myworkdayjobs.com/**", lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)


@pytest.mark.parametrize("filename", [p.name for p in FIXTURES.glob("*.html")])
def test_accepted_fixtures_scan_without_interaction(page, filename):
    load(page, (FIXTURES / filename).read_text(encoding="utf-8"))
    page.evaluate("""() => { window.interactions = []; for (const e of ['click','input','change','focusin','submit'])
      document.addEventListener(e, () => window.interactions.push(e)); }""")
    before = page.content()
    result = inspect_current_page(page, URL, wait_ms=0)
    assert result.provider == "workday"
    assert result.report.discovery_status == ("failed" if filename == "application-chooser.html" else "partial")
    assert page.url == URL
    assert page.content() == before
    assert page.evaluate("window.interactions") == []
    for field in result.report.fields:
        if field.html_type == "file" or field.control_type == "unsupported":
            assert field.discovery_status == "unsupported"


def test_dropdown_labels_required_and_search_widgets(page):
    load(page, (FIXTURES / "my-information.html").read_text(encoding="utf-8"))
    report = inspect_current_page(page, URL, 0).report
    country = next(f for f in report.fields if f.element_id == "country--country")
    assert country.label == "Country"
    assert country.required == "visually_indicated"
    assert country.required_evidence == "visual_marker"
    assert country.discovery_status == "unsupported"
    assert country.options == []
    search = next(f for f in report.fields if f.element_id == "phoneNumber--countryPhoneCode")
    assert search.discovery_status == "unsupported"
    assert search.required == "required"
    assert search.options == []
    assert [field.label for field in report.fields].count("Country Phone Code") == 1


def test_questionnaire_legend_and_dates_are_not_plain_text(page):
    load(page, (FIXTURES / "application-questions.html").read_text(encoding="utf-8"))
    report = inspect_current_page(page, URL, 0).report
    salary = next(f for f in report.fields if f.element_id == "primaryQuestionnaire--synthetic-salary-expectations")
    assert salary.label == "What are your salary expectations?"
    assert salary.required == "required"
    authorization = [f for f in report.fields if f.label == "Are you legally authorized to work in this country?"]
    assert len(authorization) == 1
    assert authorization[0].discovery_status == "unsupported"
    dates = [f for f in report.fields if f.html_type == "workday-full-date"]
    assert len(dates) == 1
    assert dates[0].label == "What is your availability date?"
    assert dates[0].discovery_status == "supported"
    assert not any("dateSection" in (f.element_id or "") for f in report.fields)


def test_disclosures_dropdowns_do_not_include_hidden_text_helpers(page):
    load(page, (FIXTURES / "voluntary-disclosures.html").read_text(encoding="utf-8"))
    report = inspect_current_page(page, URL, 0).report
    for label in ("Please select your gender.", "Please select your primary nationality"):
        fields = [field for field in report.fields if field.label == label]
        assert len(fields) == 1
        assert fields[0].discovery_status == "unsupported"


def test_selected_answers_and_credentials_never_appear(page):
    load(page, '''<title>PLANTED_TITLE</title><div data-automation-id="formField-country">
      <label id="label" for="country">Country*<span data-automation-id="promptAriaInstruction">PLANTED_INSTRUCTION</span></label>
      <button id="country" aria-haspopup="listbox" aria-labelledby="label country" aria-label="PLANTED_ARIA">PLANTED_CAPTION</button>
      <input type="text" hidden value="PLANTED_HELPER">
      <div data-automation-id="multiSelectContainer"><input value="PLANTED_VALUE">
      <ul data-automation-id="selectedItemList" role="listbox"><li role="option">PLANTED_SELECTED</li></ul></div></div>''')
    page.evaluate("history.replaceState(null, '', '?secret=PLANTED_QUERY#PLANTED_FRAGMENT')")
    result = inspect_current_page(page, URL + "?secret=PLANTED_REQUEST", 0)
    assert "PLANTED" not in result.model_dump_json()
    country = next(f for f in result.report.fields if f.element_id == "country")
    assert country.label == "Country"
    assert country.options == []


@pytest.mark.parametrize("html,code", [
    ('<input type="password" value="PLANTED_PASSWORD">', "password_field"),
    ('<input autocomplete="one-time-code" value="PLANTED_OTP">', "otp_field"),
    ('<input name="verification_code">', "otp_field"),
    ('<fieldset><button aria-haspopup="listbox"></button><input hidden type="text" autocomplete="one-time-code"></fieldset>', "otp_field"),
    ('<iframe title="recaptcha" src="https://captcha.invalid"></iframe>', "captcha_challenge"),
])
def test_existing_gates_block_before_fields_are_returned(page, html, code):
    page.route("https://captcha.invalid/", lambda r: r.fulfill(body=""))
    load(page, html)
    report = inspect_current_page(page, URL, 0).report
    assert report.discovery_status == "blocked"
    assert report.fields == []
    assert code in {i.code for i in report.issues}
    assert "PLANTED" not in report.model_dump_json()


def test_login_path_and_cross_host_are_blocked(page):
    load(page, '<label>Email<input type="email"></label>')
    page.evaluate("history.replaceState(null, '', '/login')")
    assert "login_required" in {i.code for i in inspect_current_page(page, URL, 0).report.issues}
    page.evaluate("history.replaceState(null, '', '/apply')")
    report = inspect_current_page(page, "https://other.myworkdayjobs.com/job", 0).report
    assert report.discovery_status == "blocked"
    assert report.fields == []
    assert "unexpected_redirect" in {i.code for i in report.issues}


def test_greenhouse_current_scan_matches_existing_discovery(page):
    url = "https://boards.greenhouse.io/example/jobs/1"
    page.route(url, lambda r: r.fulfill(body='<form><label>Name<input required name="name"></label></form>'))
    page.goto(url)
    expected = build_report(scan_page(page, 0), discovery_id="expected", requested_url=url)
    current = inspect_current_page(page, url, 0)
    assert current.provider == "greenhouse"
    assert current.report.discovery_status == expected.discovery_status
    assert [f.model_dump(exclude={"field_id"}) for f in current.report.fields] == [f.model_dump(exclude={"field_id"}) for f in expected.fields]


@pytest.mark.parametrize("url", ["https://myworkdayjobs.com.evil.invalid/job", "https://evil.invalid/myworkdayjobs.com",
    "https://example.com/job", "http://example.myworkdayjobs.com/job", "https://user:secret@example.myworkdayjobs.com/job",
    "https://example.myworkdayjobs.com:8443/job"])
def test_open_url_validation_rejects_unsupported_and_credentials(url):
    with pytest.raises(ValidationError):
        DiscoveryBrowserRequest(application_url=url)


def test_unknown_provider_fails_closed(page):
    assert provider_for_url("https://myworkdayjobs.com.evil.invalid") == "unknown"
    result = inspect_current_page(page, URL, 0)
    assert result.provider == "unknown"
    assert result.report.discovery_status == "failed"
    assert result.report.fields == []


def test_browser_service_owns_thread_and_preserves_manual_page(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service = DiscoveryBrowserService(session_factory=BrowserSession)
    url = "https://boards.greenhouse.io/example/jobs/1"
    html = '<form><label>Name<input required name="name" value="PRIVATE_VALUE"></label></form>'
    # Setup only: fulfill initial navigation entirely offline on the worker thread.
    class LocalSession(BrowserSession):
        def open_interactive_page(self, target):
            p = super().open_interactive_page("about:blank")
            p.route(url, lambda r: r.fulfill(body=html, content_type="text/html"))
            p.goto(target)
            return p
    service._factory = LocalSession
    try:
        service.launch(url)
        with pytest.raises(DiscoveryBrowserError):
            service.launch(url)
        result = service.scan()
        assert "PRIVATE_VALUE" not in result.model_dump_json()
        assert service._worker.call(lambda _: service._page.input_value("input")) == "PRIVATE_VALUE"
        assert service.scan().report.discovery_id != result.report.discovery_id
        service._lock.acquire()
        try:
            with pytest.raises(DiscoveryInProgressError):
                service.scan()
        finally:
            service._lock.release()
        service._worker.call(lambda _: service._page.close())
        with pytest.raises(DiscoveryBrowserError):
            service.scan()
        assert service._worker is None
    finally:
        service.close()
        service.close()
    with pytest.raises(DiscoveryBrowserError):
        service.scan()
    assert list(tmp_path.iterdir()) == []


def test_ui_validation_no_store_and_no_scan_without_open():
    service = DiscoveryBrowserService()
    app = FastAPI()
    app.include_router(build_router(lambda: service))
    with TestClient(app) as client:
        response = client.get("/discovery-browser")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert "Scan current page" in response.text
        response = client.post("/discovery-browser/open", data={"application_url": "https://invalid.example/PRIVATE_INPUT"})
        assert response.status_code == 422
        assert "PRIVATE_INPUT" not in response.text
        assert client.post("/discovery-browser/scan").status_code == 409
        assert client.post("/discovery-browser/close").status_code == 200


def test_workday_adapter_static_no_interaction_calls():
    import inspect
    from app.form_discovery import current_page
    source = inspect.getsource(current_page)
    for forbidden in (".click(", ".fill(", ".goto(", ".press(", ".evaluate_handle(", ".set_input_files("):
        assert forbidden not in source


@pytest.mark.parametrize("kind,expected", [
    ("launch", "Chromium could not start"),
    ("denied", "ERR_NETWORK_ACCESS_DENIED"),
    ("navigation", "posting could not be loaded"),
    ("unexpected", "Could not open the discovery browser"),
])
def test_launch_failures_are_distinguished_sanitized_and_released(monkeypatch, kind, expected):
    from app.browser.browser_session import BrowserLaunchError, BrowserNavigationError
    from app.form_discovery import browser_service

    error = {
        "launch": BrowserLaunchError("PRIVATE_DETAIL"),
        "denied": BrowserNavigationError("PRIVATE_DETAIL"),
        "navigation": BrowserNavigationError("PRIVATE_DETAIL"),
        "unexpected": RuntimeError("PRIVATE_DETAIL"),
    }[kind]
    if kind == "denied":
        error.__cause__ = RuntimeError("ERR_NETWORK_ACCESS_DENIED: PRIVATE_URL?PRIVATE_TOKEN")
    workers = []

    class FailingWorker:
        def __init__(self, factory):
            self.closed = False
            workers.append(self)

        def start(self):
            if kind == "launch":
                raise error

        def call(self, function):
            raise error

        def close(self):
            self.closed = True

    monkeypatch.setattr(browser_service, "BrowserWorker", FailingWorker)
    service = DiscoveryBrowserService()
    with pytest.raises(DiscoveryBrowserError) as caught:
        service.launch(URL)
    assert expected in str(caught.value)
    assert "PRIVATE" not in str(caught.value)
    assert workers[0].closed
    assert service._worker is None and service._page is None
    assert service._opened_url == ""
    # A failed launch releases the lock, so the user can explicitly try again.
    assert service._lock.acquire(blocking=False)
    service._lock.release()
