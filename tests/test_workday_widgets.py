"""M15 synthetic widget, approval, no-overwrite and upload boundary checks."""

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.form_discovery.routes import build_router
from app.mapping_review.models import DecisionRequest
from app.mapping_review.corrections import CorrectionInvalidError, validate_correction
from app.mapping_review.service import ReviewError
from test_workday_review import FIXTURES, change, complete, services


def profile_answer(profile, question, answer):
    data = yaml.safe_load(profile.read_text(encoding="utf-8"))
    data["reusable_answers"] = [{"question": question, "answer": answer,
        "provenance": "user_supplied", "verification_status": "verified"}]
    profile.write_text(yaml.safe_dump(data), encoding="utf-8")


def phone_setup(browser, profile):
    profile_answer(profile, "Phone Device Type", "Mobile")
    change(browser, """() => {
      window.forbiddenClicks=0; window.optionClicks=0;
      const button=document.getElementById('phoneNumber--phoneType');
      button.textContent='Select One';
      button.onclick=()=>{
        if(button.getAttribute('aria-expanded')==='true') return;
        button.setAttribute('aria-expanded','true');button.setAttribute('aria-controls','phone-menu');
        const menu=document.createElement('ul');menu.id='phone-menu';menu.setAttribute('role','listbox');
        for(const label of ['Select One','Fax','Landline','Mobile','Pager']) {
          const item=document.createElement('li');item.setAttribute('role','option');item.textContent=label;
          if(label==='Select One')item.setAttribute('aria-disabled','true');
          else item.onclick=()=>{window.optionClicks++;button.textContent=label;
            setTimeout(()=>{menu.remove();button.removeAttribute('aria-expanded');button.removeAttribute('aria-controls');},30);};
          menu.appendChild(item);
        }document.body.appendChild(menu);
      };
      document.querySelectorAll('[data-automation-id="pageFooter"] button').forEach(b=>
        b.onclick=()=>window.forbiddenClicks++);
    }""")


def test_phone_type_uses_signed_exact_choice_and_waits_for_menu_closure(services):
    browser, reviews, profile = services
    phone_setup(browser, profile)
    view, _ = complete(browser, reviews)
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "verified"
    row = next(row for row in result.fields if row.label == "Phone Device Type")
    assert row.status == "filled_verified"
    assert browser._worker.call(lambda _: browser._page.evaluate("[window.optionClicks,window.forbiddenClicks]")) == [1, 0]
    assert "Mobile" not in result.model_dump_json()


@pytest.mark.parametrize("existing", ["Landline", "Mobile", "Unrecognized caption", ""])
def test_phone_never_overwrites_any_non_placeholder_caption(services, existing):
    browser, reviews, profile = services
    phone_setup(browser, profile)
    browser._worker.call(lambda _: browser._page.locator('[id="phoneNumber--phoneType"]').evaluate(
        "(el,value)=>el.textContent=value", existing))
    view, _ = complete(browser, reviews)
    result = browser.fill_review(reviews, view.review_id)
    row = next(row for row in result.fields if row.label == "Phone Device Type")
    assert row.reason == "preexisting_value"
    assert browser._worker.call(lambda _: browser._page.evaluate("window.optionClicks")) == 0


def test_phone_options_changed_after_review_stop_without_selecting(services):
    browser, reviews, profile = services
    phone_setup(browser, profile)
    view, _ = complete(browser, reviews)
    change(browser, "document.addEventListener('click',e=>{if(e.target.id==='phoneNumber--phoneType') document.getElementById('phone-menu').lastChild.remove();})")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert browser._worker.call(lambda _: browser._page.evaluate("window.optionClicks")) == 0


def date_setup(browser, profile):
    html = (FIXTURES / "application-questions.html").read_text(encoding="utf-8")
    browser._worker.call(lambda _: browser._page.set_content(html))
    profile_answer(profile, "What is your availability date?", "2028-02-29")


def test_full_date_is_one_iso_approved_field_with_double_readback(services):
    browser, reviews, profile = services
    date_setup(browser, profile)
    view, _ = complete(browser, reviews)
    assert any(field.proposed_value == "2028-02-29" for field in view.fields)
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "verified"
    assert browser._worker.call(lambda _: browser._page.locator('input[role="spinbutton"]').evaluate_all(
        "els=>els.map(e=>e.value)")) == ["2", "29", "2028"]
    assert "2028" not in result.model_dump_json()


@pytest.mark.parametrize("invalid", ["2027-02-29", "2028-13-01", "2028-2-01", "02/01/2028", "0000-01-01"])
def test_date_validation_rejects_invalid_or_ambiguous_dates(services, invalid):
    browser, _, profile = services
    date_setup(browser, profile)
    field = next(field for field in browser.scan().report.fields if field.html_type == "workday-full-date")
    with pytest.raises(CorrectionInvalidError):
        validate_correction(field, invalid)


@pytest.mark.parametrize("error", ["aria_invalid", "visible_error"])
def test_matching_date_with_portal_validation_error_is_not_verified(services, error):
    browser, reviews, profile = services
    date_setup(browser, profile)
    view, _ = complete(browser, reviews)
    if error == "aria_invalid":
        change(browser, """document.addEventListener('input',e=>{
          if(e.target.dataset.automationId==='dateSectionYear-input')e.target.setAttribute('aria-invalid','true');
        })""")
    else:
        change(browser, """document.addEventListener('input',e=>{
          if(e.target.dataset.automationId==='dateSectionYear-input')
          e.target.closest('[data-automation-id^=\"formField-\"]').insertAdjacentHTML('beforeend',
            '<div data-automation-id="errorMessage">Synthetic date rejected</div>');
        })""")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert result.fields[0].status == "mismatch"
    assert result.fields[0].reason == "portal_validation_error"


def test_partially_populated_date_stays_untouched(services):
    browser, reviews, profile = services
    date_setup(browser, profile)
    view, _ = complete(browser, reviews)
    change(browser, "document.querySelector('[data-automation-id=\"dateSectionMonth-input\"]').value='7'")
    result = browser.fill_review(reviews, view.review_id)
    assert next(row for row in result.fields if row.label == "What is your availability date?").reason == "preexisting_value"
    assert browser._worker.call(lambda _: browser._page.locator('input[role="spinbutton"]').evaluate_all(
        "els=>els.map(e=>e.value)")) == ["7", "", ""]


def test_date_side_effect_stops_before_overwriting_later_segment(services):
    browser, reviews, profile = services
    date_setup(browser, profile)
    view, _ = complete(browser, reviews)
    change(browser, "document.addEventListener('input',()=>document.querySelector('[data-automation-id=\"dateSectionDay-input\"]').value='18')")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert browser._worker.call(lambda _: browser._page.locator('[data-automation-id="dateSectionDay-input"]').input_value()) == "18"


@pytest.mark.parametrize("attribute,value,code", [("type", "password", "password_field"),
    ("autocomplete", "one-time-code", "otp_field"), ("name", "verification_code", "otp_field")])
def test_date_aggregation_never_hides_credential_gates(services, attribute, value, code):
    browser, _, profile = services
    date_setup(browser, profile)
    browser._worker.call(lambda _: browser._page.locator('input[role="spinbutton"]').first.evaluate(
        "(element,pair)=>element.setAttribute(pair[0],pair[1])", [attribute, value]))
    report = browser.scan().report
    assert report.discovery_status == "blocked"
    assert code in {issue.code for issue in report.issues}
    assert not report.fields


@pytest.mark.parametrize("script", [
    "document.querySelector('[data-automation-id=\"dateSectionDay-input\"]').remove()",
    "document.querySelector('[data-automation-id=\"dateInputWrapper\"]').insertAdjacentHTML('beforeend','<input>')",
    "document.querySelector('[data-automation-id=\"dateSectionDay-input\"]').type='checkbox'",
])
def test_unrecognized_date_shapes_stay_unsupported(services, script):
    browser, _, profile = services
    date_setup(browser, profile)
    change(browser, script)
    report = browser.scan().report
    assert not any(field.html_type == "workday-full-date" for field in report.fields)
    dates = [field for field in report.fields if field.element_id and "dateSection" in field.element_id]
    assert dates and all(field.discovery_status == "unsupported" for field in dates)


def resume_setup(browser, profile, *, show_attachment=True):
    html = (FIXTURES / "my-experience.html").read_text(encoding="utf-8")
    browser._worker.call(lambda _: browser._page.set_content(html))
    data = yaml.safe_load(profile.read_text(encoding="utf-8"))
    data["resume_references"] = [{"label": "Synthetic resume", "path": "candidate_data/resumes/example.txt"}]
    profile.write_text(yaml.safe_dump(data), encoding="utf-8")
    file = profile.parent / "candidate_data" / "resumes" / "example.txt"
    file.parent.mkdir(parents=True)
    file.write_text("Synthetic test document. No candidate facts.", encoding="utf-8")
    if show_attachment:
        change(browser, """document.querySelector('input[type=file]').addEventListener('change',e=>{
          const item=document.createElement('div');item.dataset.automationId='file-upload-item';
          const shown=document.createElement('span');shown.dataset.automationId='file-upload-item-name';
          const success=document.createElement('span');success.dataset.automationId='file-upload-successful';
          success.textContent='Synthetic upload accepted';
          shown.textContent=e.target.files[0].name;item.append(shown,success);e.target.parentElement.appendChild(item);
        })""")
    return file


def test_experience_review_is_resume_only_and_upload_needs_preview_and_confirmation(services):
    browser, reviews, profile = services
    resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    assert [field.field_label for field in view.fields if "approve" in field.allowed_actions] == ["Resume"]
    assert browser.preview_resume(reviews, view.review_id)["filename"] == "example.txt"
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "partial"
    assert result.fields[0].reason == "upload_not_confirmed"
    assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id, True)


def test_resume_upload_requires_positive_portal_attachment_readback(services):
    browser, reviews, profile = services
    resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    browser.preview_resume(reviews, view.review_id)
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "verified"
    assert result.fields[0].status == "filled_verified"
    assert "example.txt" not in result.model_dump_json()


@pytest.mark.parametrize("condition,reason", [("unpreviewed", "resume_preview_required"),
    ("changed_file", "resume_preview_required"), ("existing_attachment", "preexisting_value")])
def test_upload_preserves_existing_attachments_and_rechecks_previewed_file(services, condition, reason):
    browser, reviews, profile = services
    file = resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    if condition != "unpreviewed":
        browser.preview_resume(reviews, view.review_id)
    if condition == "changed_file":
        file.write_text("Changed synthetic document", encoding="utf-8")
    if condition == "existing_attachment":
        change(browser, "document.querySelector('[data-automation-id=\"attachments-FileUpload\"]').insertAdjacentHTML('beforeend','<span data-automation-id=fileName>existing.txt</span>')")
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "partial"
    assert result.fields[0].reason == reason
    assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""


def test_chooser_state_without_portal_attachment_is_not_verified(services):
    browser, reviews, profile = services
    resume_setup(browser, profile, show_attachment=False)
    view, _ = complete(browser, reviews)
    browser.preview_resume(reviews, view.review_id)
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "stopped"
    assert result.fields[0].status == "mismatch"


def test_workday_upload_preserves_accept_restriction_and_refuses_wrong_extension(services):
    from app.form_discovery.browser_service import DiscoveryBrowserError

    browser, reviews, profile = services
    resume_setup(browser, profile)
    change(browser, "document.querySelector('input[type=file]').setAttribute('accept','.pdf')")
    report = browser.scan().report
    assert next(field for field in report.fields if field.html_type == "workday-resume").accept == ".pdf"
    view, _ = complete(browser, reviews)
    with pytest.raises(DiscoveryBrowserError, match="resume_extension_not_accepted"):
        browser.preview_resume(reviews, view.review_id)
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.fields[0].reason == "resume_extension_not_accepted"
    assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""


def test_filename_without_portal_success_marker_is_not_verified(services):
    browser, reviews, profile = services
    resume_setup(browser, profile)
    change(browser, """document.querySelector('input[type=file]').addEventListener('change',()=>
      document.querySelector('[data-automation-id="file-upload-successful"]').remove())""")
    view, _ = complete(browser, reviews)
    browser.preview_resume(reviews, view.review_id)
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "stopped"
    assert result.fields[0].status == "mismatch"


def test_pending_attachment_item_without_filename_or_input_value_is_preserved(services):
    browser, reviews, profile = services
    resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    browser.preview_resume(reviews, view.review_id)
    change(browser, "document.querySelector('[data-automation-id=\"attachments-FileUpload\"]').insertAdjacentHTML('beforeend','<div data-automation-id=file-upload-item></div>')")
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "partial"
    assert result.fields[0].reason == "preexisting_value"
    assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""


def test_attachment_added_during_final_file_check_prevents_upload(services, monkeypatch):
    from app.form_discovery import workday_widgets

    browser, reviews, profile = services
    resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    browser.preview_resume(reviews, view.review_id)
    original = workday_widgets.still_unchanged

    def check_then_attach(resume):
        unchanged = original(resume)
        browser._page.locator('[data-automation-id="attachments-FileUpload"]').evaluate(
            "element=>element.insertAdjacentHTML('beforeend','<div data-automation-id=file-upload-item></div>')")
        return unchanged

    monkeypatch.setattr(workday_widgets, "still_unchanged", check_then_attach)
    result = browser.fill_review(reviews, view.review_id, True)
    assert result.status == "stopped"
    assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""


def test_upload_preview_route_shows_filename_and_separate_confirmation_without_uploading(services):
    browser, reviews, profile = services
    resume_setup(browser, profile)
    view, _ = complete(browser, reviews)
    app = FastAPI()
    app.include_router(build_router(lambda: browser, lambda: reviews))
    with TestClient(app) as client:
        url = "/discovery-browser/upload-preview"
        payload = {"review_id": view.review_id}
        assert client.post(url, data=payload, headers={"origin": "https://elsewhere.test"}).status_code == 403
        response = client.post(url, data=payload)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert "example.txt" in response.text and 'name="confirm_upload"' in response.text
        assert str(profile.parent) not in response.text
        assert browser._worker.call(lambda _: browser._page.locator('input[type=file]').input_value()) == ""
