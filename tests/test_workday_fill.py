"""Focused local Chromium checks for approved current-page text filling."""

import ast
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.form_discovery.routes import build_router
from app.mapping_review.service import ReviewError
from test_workday_review import change, complete, services


def test_fills_only_approved_text_and_consumes_review(services):
    browser, reviews, profile = services
    before = profile.read_bytes()
    view, _ = complete(browser, reviews)
    change(browser, """() => {window.clicks=0;window.submits=0;
      document.addEventListener('click',()=>window.clicks++);
      document.addEventListener('submit',e=>{e.preventDefault();window.submits++});}""")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "verified"
    assert len(result.fields) == 4
    assert all(row.status == "filled_verified" for row in result.fields)
    assert result.manual_count > 0
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--firstName"]').input_value()) == "Alex"
    assert browser._worker.call(lambda _: browser._page.evaluate("[window.clicks,window.submits]")) == [0, 0]
    assert profile.read_bytes() == before
    assert "Alex" not in result.model_dump_json()
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)


def test_existing_values_are_never_overwritten(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, "document.getElementById('name--legalName--firstName').value='Existing'")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "partial"
    assert any(row.reason == "preexisting_value" for row in result.fields)
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--firstName"]').input_value()) == "Existing"


@pytest.mark.parametrize("script", [
    "document.body.insertAdjacentHTML('beforeend','<input type=password>')",
    "history.pushState({},'', '/other-job')",
    "document.querySelector('[data-automation-id=applyFlowMyInfoPage]').remove()",
])
def test_stale_or_gated_page_refuses_filling(services, script):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, script)
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)


def test_change_during_fill_stops_remaining_writes(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, """() => {window.inputCount=0;document.addEventListener('input',()=>{
      window.inputCount++; if(window.inputCount===1)
      document.body.insertAdjacentHTML('beforeend','<input type=password>');});}""")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert browser._worker.call(lambda _: browser._page.evaluate("window.inputCount")) == 1
    assert any(row.status == "not_attempted" for row in result.fields)
    assert all(row.status != "filled_verified" for row in result.fields)


def test_readback_mismatch_stops_remaining_writes(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, "document.addEventListener('input',e=>{e.target.value='Changed';})")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert result.fields[0].status == "mismatch"
    assert all(row.status == "not_attempted" for row in result.fields[1:])


def test_fill_route_requires_confirmation_origin_and_completed_review(services):
    browser, reviews, _ = services
    view = browser.start_review(reviews)
    app = FastAPI()
    app.include_router(build_router(lambda: browser, lambda: reviews))
    with TestClient(app) as client:
        assert client.post('/discovery-browser/fill', data={'review_id': view.review_id}).status_code == 422
        payload = {'review_id': view.review_id, 'confirm_fill': 'yes'}
        assert client.post('/discovery-browser/fill', data=payload, headers={'origin': 'https://elsewhere.test'}).status_code == 403
        assert client.post('/discovery-browser/fill', data=payload).status_code == 409
        view, _ = complete(browser, reviews)
        payload['review_id'] = view.review_id
        response = client.post('/discovery-browser/fill', data=payload)
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        assert 'filled_verified' in response.text and 'Alex' not in response.text
        assert client.post('/discovery-browser/fill', data=payload).status_code == 409


def test_workday_filling_has_no_navigation_or_button_actions():
    source = Path('app/form_discovery/workday_fill.py').read_text(encoding='utf-8')
    calls = {node.func.attr for node in ast.walk(ast.parse(source))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    assert not calls.intersection({'click', 'press', 'goto', 'reload', 'go_back', 'go_forward', 'submit', 'set_input_files'})


def test_final_pass_detects_an_earlier_value_changed_by_a_later_input(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, """document.addEventListener('input',e=>{
      if(e.target.id==='address--city') document.getElementById('name--legalName--firstName').value='Changed';
    })""")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == "stopped"
    assert result.fields[0].status == "mismatch"


def test_profile_change_refuses_filling(services):
    import yaml

    browser, reviews, profile = services
    view, _ = complete(browser, reviews)
    data = yaml.safe_load(profile.read_text(encoding='utf-8'))
    data['personal_information']['first_name'] = 'Different'
    profile.write_text(yaml.safe_dump(data), encoding='utf-8')
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--firstName"]').input_value()) == ''


def test_timeout_during_locator_inspection_prevents_the_write(services, monkeypatch):
    from app.form_discovery import workday_fill

    browser, reviews, _ = services
    view, artifact = complete(browser, reviews)
    original = workday_fill.resolve_target
    calls = 0

    def resolve_then_timeout(page, field):
        nonlocal calls
        target = original(page, field)
        calls += 1
        # Planning resolves each target once. Expire the operation during the
        # first field's final locator check, as the service does on worker timeout.
        if calls == len(artifact.approved_fields) + 1:
            browser._revision += 1
        return target

    monkeypatch.setattr(workday_fill, 'resolve_target', resolve_then_timeout)
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == 'stopped'
    assert all(row.status == 'not_attempted' for row in result.fields)
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--firstName"]').input_value()) == ''


def test_a_later_field_populated_during_filling_is_preserved(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    change(browser, """document.addEventListener('input',e=>{
      if(e.target.id==='name--legalName--firstName')
        document.getElementById('name--legalName--lastName').value='Existing';
    })""")
    result = browser.fill_review(reviews, view.review_id)
    assert result.status == 'partial'
    row = next(row for row in result.fields if row.label == 'Family Name')
    assert row.reason == 'preexisting_value'
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--lastName"]').input_value()) == 'Existing'


def test_expired_review_cannot_fill(services):
    from datetime import timedelta

    browser, reviews, _ = services
    view, artifact = complete(browser, reviews)
    reviews._clock = lambda: artifact.expires_at + timedelta(seconds=1)
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)
    assert browser._worker.call(lambda _: browser._page.locator('[id="name--legalName--firstName"]').input_value()) == ''


def test_closed_window_cannot_fill(services):
    browser, reviews, _ = services
    view, _ = complete(browser, reviews)
    browser._worker.call(lambda _: browser._page.close())
    with pytest.raises(ReviewError):
        browser.fill_review(reviews, view.review_id)
