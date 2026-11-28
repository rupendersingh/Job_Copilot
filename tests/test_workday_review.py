"""M14 local Workday mapping, page binding and signed-review boundaries."""

from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application_execution.approval_gate import ApprovalGateError, verify_approval
from app.browser.browser_session import BrowserSession
from app.field_mapping import safety_rules
from app.form_discovery.browser_service import DiscoveryBrowserError, DiscoveryBrowserService
from app.form_discovery.routes import build_router
from app.mapping_review.models import DecisionRequest
from app.mapping_review.routes import build_router as review_router
from app.mapping_review.service import (
    ApprovalVerificationError, DecisionNotAllowedError, MappingReviewService,
    ReviewInvalidatedError, ReviewStartError,
)

FIXTURES = Path(__file__).parent / "fixtures" / "workday"
URL = "https://example.wd3.myworkdayjobs.com/en-US/jobs/job/example"


@pytest.fixture
def services(tmp_path):
    profile = tmp_path / "profile.yaml"
    data = yaml.safe_load((FIXTURES.parents[2] / "candidate_data" / "profile.example.yaml").read_text(encoding="utf-8"))
    data.update({
        "profile_version": 1,
        "personal_information": {"first_name": "Alex", "last_name": "Example",
                                 "email": "alex@example.test", "phone": "+1 555 0100"},
        "location": {"city": "Example City", "country": "Example Country"},
    })
    profile.write_text(yaml.safe_dump(data), encoding="utf-8")
    reviews = MappingReviewService(profile)
    browser = DiscoveryBrowserService(lambda: BrowserSession())
    browser.launch("about:blank")
    browser._opened_url = URL
    browser._worker.call(lambda _: browser._page.route(
        "https://example.wd3.myworkdayjobs.com/**",
        lambda route: route.fulfill(body=(FIXTURES / "my-information.html").read_text(encoding="utf-8"),
                                    content_type="text/html")))
    browser._worker.call(lambda _: browser._page.goto(URL))
    try:
        yield browser, reviews, profile
    finally:
        browser.close()


def change(browser, script):
    browser._worker.call(lambda _: browser._page.evaluate(script))


def complete(browser, reviews):
    view = browser.start_review(reviews)
    for field in view.fields:
        if "approve" in field.allowed_actions:
            reviews.decide(view.review_id, field.field_id, DecisionRequest(action="approve"))
    return view, reviews.complete(view.review_id)


def test_information_aliases_schema_gaps_and_no_browser_interaction(services):
    browser, reviews, profile = services
    before = profile.read_bytes()
    change(browser, """() => {window.events=[]; for(const e of ['click','input','change','focusin','submit'])
      document.addEventListener(e,()=>window.events.push(e));}""")
    view = browser.start_review(reviews)
    fields = {field.field_label: field for field in view.fields}
    assert fields["Given Name(s)"].proposed_value == "Alex"
    assert fields["Family Name"].proposed_value == "Example"
    assert fields["Phone Number"].proposed_value == "+1 555 0100"
    assert fields["City"].proposed_value == "Example City"
    for label in ("Address Line 1", "Address Line 2", "Address Line 3", "Postal Code",
                  "Local Given Name(s)", "Local Family Name", "Phone Extension"):
        assert fields[label].proposed_value is None
        assert fields[label].allowed_actions == []
    for label in ("Country", "Country Phone Code", "Phone Device Type"):
        assert fields[label].mapping_status == "unsupported"
        with pytest.raises(DecisionNotAllowedError):
            reviews.decide(view.review_id, fields[label].field_id, DecisionRequest(action="approve"))
    assert profile.read_bytes() == before
    assert browser._worker.call(lambda _: browser._page.evaluate("window.events")) == []
    assert browser._worker.call(lambda _: browser._page.locator('input[type=text]').evaluate_all(
        "els => els.every(el => el.value === '')"))


def test_signed_approval_is_verified_and_cannot_enter_greenhouse_execution(services):
    browser, reviews, _ = services
    _, artifact = complete(browser, reviews)
    assert len(artifact.approved_fields) == 4
    assert reviews.verify(artifact).valid
    changed = artifact.model_copy(deep=True)
    changed.snapshot_digest = "0" * 64
    with pytest.raises(ApprovalVerificationError, match="token_invalid"):
        reviews.verify(changed)
    with pytest.raises(ApprovalGateError, match="Greenhouse"):
        verify_approval(reviews, artifact)


@pytest.mark.parametrize("script", [
    "document.querySelector('[data-automation-id=applyFlowMyInfoPage]').setAttribute('data-automation-id','applyFlowPrimaryQuestionsPage')",
    "document.querySelector('label[for=\\\"address--city\\\"]').textContent='Different question'",
    "document.querySelector('input').remove()",
    "document.body.insertAdjacentHTML('beforeend','<label>Email<input type=email></label>')",
    "document.body.insertAdjacentHTML('beforeend','<input type=password value=PRIVATE_PASSWORD>')",
    "history.pushState({},'', '/en-US/jobs/job/different/apply')",
])
def test_structure_step_url_or_gate_change_discards_approval(services, script):
    browser, reviews, _ = services
    view, artifact = complete(browser, reviews)
    change(browser, script)
    with pytest.raises(ApprovalVerificationError, match="invalidated"):
        reviews.verify(artifact)
    current = reviews.view(view.review_id)
    assert current.invalidation_reason == "page_changed"
    assert current.fields == [] and current.approval is None


@pytest.mark.parametrize("action", ["scan", "close", "window_close", "new_review"])
def test_new_scan_close_or_review_invalidates_earlier_approval(services, action):
    browser, reviews, _ = services
    view, artifact = complete(browser, reviews)
    if action == "scan":
        browser.scan()
    elif action == "close":
        browser.close()
    elif action == "window_close":
        browser._worker.call(lambda _: browser._page.close())
    else:
        browser.start_review(reviews)
    with pytest.raises(ApprovalVerificationError, match="invalidated"):
        reviews.verify(artifact)
    assert reviews.view(view.review_id).fields == []


def test_changed_page_refuses_decisions_and_complete(services):
    browser, reviews, _ = services
    view = browser.start_review(reviews)
    field = next(f for f in view.fields if "approve" in f.allowed_actions)
    change(browser, "document.body.innerHTML='<h1>Session ended</h1>'")
    with pytest.raises(ReviewInvalidatedError):
        reviews.decide(view.review_id, field.field_id, DecisionRequest(action="approve"))
    with pytest.raises(ReviewInvalidatedError):
        reviews.complete(view.review_id)


@pytest.mark.parametrize("filename", ["my-experience.html", "application-chooser.html"])
def test_unapproved_or_repeatable_steps_refuse_review(services, filename):
    browser, reviews, _ = services
    html = (FIXTURES / filename).read_text(encoding="utf-8")
    browser._worker.call(lambda _: browser._page.set_content(html))
    with pytest.raises(DiscoveryBrowserError):
        browser.start_review(reviews)


def test_workday_report_cannot_bypass_live_binding(services):
    browser, reviews, _ = services
    with pytest.raises(ReviewStartError, match="discovery browser"):
        reviews.start(browser.scan().report)


@pytest.mark.shipped_safety_rules
def test_dormant_categories_stay_dormant_and_credentials_still_block(services):
    browser, reviews, profile = services
    assert not safety_rules.RESTRICTED_QUESTIONS_ENABLED
    html = '''<div data-automation-id="applyFlowVoluntaryDisclosuresPage">
      <label for="answer">Please select your gender.</label><input id="answer" type="text"></div>'''
    browser._worker.call(lambda _: browser._page.set_content(html))
    data = yaml.safe_load(profile.read_text(encoding="utf-8"))
    data["reusable_answers"] = [{"question": "Please select your gender.", "answer": "Synthetic answer",
                                "provenance": "user_supplied", "verification_status": "verified"}]
    profile.write_text(yaml.safe_dump(data), encoding="utf-8")
    view = browser.start_review(reviews)
    assert view.fields[0].proposed_value == "Synthetic answer"
    change(browser, "document.body.insertAdjacentHTML('beforeend','<input type=password>')")
    with pytest.raises(DiscoveryBrowserError):
        browser.start_review(reviews)


def test_active_restrictions_produce_no_proposals(services):
    browser, reviews, _ = services
    html = (FIXTURES / "voluntary-disclosures.html").read_text(encoding="utf-8")
    browser._worker.call(lambda _: browser._page.set_content(html))
    view = browser.start_review(reviews)
    assert all(f.proposed_value is None for f in view.fields)
    assert any(f.mapping_status == "restricted" for f in view.fields)


def test_plain_form_review_flow_and_cross_origin_refusal(services):
    browser, reviews, _ = services
    app = FastAPI()
    app.include_router(build_router(lambda: browser, lambda: reviews))
    app.include_router(review_router(lambda: reviews))
    with TestClient(app) as client:
        bad = client.post("/discovery-browser/review", headers={"origin": "https://other.example"})
        assert bad.status_code == 403
        result = client.post("/discovery-browser/review", follow_redirects=False)
        assert result.status_code == 303 and result.headers["cache-control"] == "no-store"
        page = client.get(result.headers["location"], headers={"accept": "text/html"})
        assert page.status_code == 200 and "Alex" in page.text and "Given Name(s)" in page.text


def test_enriched_address_facts_reach_the_signed_workday_review(services):
    from app.candidate_profile.enrichment import enrichment_changes
    from app.candidate_profile.service import ProfileService

    browser, reviews, path = services
    profiles = ProfileService()
    source = {"identity": {"address": {"line1": "12 Example Street", "line2": "Unit 4", "postal_code": "00123"}}}
    changes, _ = enrichment_changes(source, profiles.load(path))
    profiles.update(path, changes)
    _, artifact = complete(browser, reviews)
    assert reviews.verify(artifact).valid
    approved = {field.field_label: field.approved_value for field in artifact.approved_fields}
    assert len(approved) == 7
    assert approved["Address Line 1"] == "12 Example Street"
    assert approved["Address Line 2"] == "Unit 4"
    assert approved["Postal Code"] == "00123"
    assert "Address Line 3" not in approved and "Country" not in approved


def test_supplied_salary_answers_reach_the_captured_questions_review(services):
    from app.candidate_profile.enrichment import enrichment_changes
    from app.candidate_profile.service import ProfileService

    browser, reviews, path = services
    profiles = ProfileService()
    source = {"compensation": {"current_salary": 120000, "currency": "USD"},
              "availability": {"open_to_relocation": True}}
    changes, _ = enrichment_changes(source, profiles.load(path))
    changes["application_preferences"] = {"salary_expectations": "150000 USD"}
    profiles.update(path, changes)
    html = (FIXTURES / "application-questions.html").read_text(encoding="utf-8")
    browser._worker.call(lambda _: browser._page.set_content(html))
    view = browser.start_review(reviews)
    fields = {field.field_label: field for field in view.fields}
    assert fields["What is your current salary?"].proposed_value == "120000 USD"
    assert fields["What are your salary expectations?"].proposed_value == "150000 USD"
    assert fields["Are you open to relocation?"].mapping_status == "unsupported"
