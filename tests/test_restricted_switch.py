"""The restricted-question switch (user decision 2026-11-22).

Shipped setting: question categories off, credential rule always on. Synthetic data only.
"""

from __future__ import annotations

import pytest

from app.application_execution.page_verifier import live_is_restricted
from app.field_mapping import safety_rules
from app.field_mapping.safety_rules import classify_restricted
from app.mapping_review.digest import mapping_rules_version
from test_field_mapping import make_field, make_profile, map_one, options

pytestmark = pytest.mark.shipped_safety_rules

WORK_AUTH = "Are you legally authorized to work in the United States?"
CREDENTIAL_LABELS = ("Password", "Create a passcode", "One time code", "Verification code", "Sign in email")


def saved(question: str, text: str) -> dict:
    return {"question": question, "answer": text, "provenance": "user_supplied", "verification_status": "verified"}


def test_question_list_is_switched_off_as_shipped() -> None:
    assert safety_rules.RESTRICTED_QUESTIONS_ENABLED is False
    assert [rule.category for rule in safety_rules.active_rules()] == ["credential"]


@pytest.mark.parametrize("label", [WORK_AUTH, "Will you now or in the future require visa sponsorship?",
                                   "Are you a citizen?", "Gender", "Race / Ethnicity", "Disability status",
                                   "Veteran status", "Date of birth"])
def test_question_categories_are_not_restricted_when_off(label: str) -> None:
    assert classify_restricted(label=label) is None


def test_demographic_options_are_not_scanned_when_off() -> None:
    assert classify_restricted(label="Please choose", option_labels=["Male", "Female", "Asian"]) is None


@pytest.mark.parametrize("label", CREDENTIAL_LABELS)
def test_credential_fields_stay_restricted_when_off(label: str) -> None:
    match = classify_restricted(label=label)
    assert match is not None and match.category == "credential"


def test_work_authorization_question_maps_from_a_verified_saved_answer() -> None:
    profile = make_profile(reusable_answers=[saved(WORK_AUTH, "Yes")])
    result = map_one(make_field(WORK_AUTH, "select", options=options("Yes", "No")), profile)
    assert result.mapping_status == "matched"
    assert result.match_basis == "reusable_answer" and result.proposed_value == "Yes"


def test_work_authorization_question_without_a_saved_answer_is_not_guessed() -> None:
    result = map_one(make_field(WORK_AUTH, "select", options=options("Yes", "No")))
    assert result.mapping_status != "matched" and result.proposed_value is None


def test_profile_work_authorization_preference_is_still_not_a_mapping_source() -> None:
    assert "application_preferences.work_authorization" in safety_rules.FORBIDDEN_SOURCE_PATHS
    assert "application_preferences.requires_sponsorship" in safety_rules.FORBIDDEN_SOURCE_PATHS


def test_password_field_is_still_restricted_in_mapping_and_live_checks() -> None:
    field = make_field("Password", "text", sensitive=True, status="restricted")
    assert map_one(field).mapping_status == "restricted"
    assert live_is_restricted(field)
    assert not live_is_restricted(make_field(WORK_AUTH, "select", options=options("Yes", "No")))


def test_switching_the_list_changes_the_rules_version(monkeypatch: pytest.MonkeyPatch) -> None:
    off = mapping_rules_version()
    monkeypatch.setattr(safety_rules, "RESTRICTED_QUESTIONS_ENABLED", True)
    on = mapping_rules_version()
    assert off != on
    assert classify_restricted(label=WORK_AUTH) is not None
