"""Milestone 6 tests: deterministic, transient field mapping. No browser is used."""

from __future__ import annotations

import ast
import hashlib
import logging
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app.main as main_module
from app.candidate_profile.models import CandidateProfile
from app.candidate_profile.service import ProfileService
from app.field_mapping import (
    FieldMappingService,
    MappingInputError,
    MappingProfileInvalidError,
    MappingProfileNotFoundError,
    map_fields,
)
from app.field_mapping.aliases import SCHEMA_GAP_LABELS, TARGETS, lookup_target, validate_registry
from app.field_mapping.models import FieldMappingResult
from app.field_mapping.normalizer import normalize_label
from app.field_mapping.safety_rules import FORBIDDEN_SOURCE_PATHS, classify_restricted
from app.form_discovery.models import DiscoveredField, DiscoveryReport, FieldIssue, FieldOption
from app.job_intelligence.repository import JobRepository

# Synthetic candidate facts only. None of this is real data.
SYN_NAME, SYN_EMAIL, SYN_PHONE = "Alex Example", "alex@example.test", "+1 555 0100"
SYN_CITY, SYN_REGION, SYN_COUNTRY = "Springfield", "Exampleshire", "Examplestan"
SYN_SALARY, SYN_NOTICE = "100000 USD", "30 days"
SYN_LINKEDIN, SYN_RESUME_LABEL = "https://www.linkedin.com/in/alex-example", "Main resume"

PROFILE_DICT = {
    "profile_version": 1,
    "personal_information": {"full_name": SYN_NAME, "email": SYN_EMAIL, "phone": SYN_PHONE},
    "location": {"city": SYN_CITY, "region": SYN_REGION, "country": SYN_COUNTRY},
    "professional_summary": None,
    "employment_history": [],
    "education": [],
    "skills": [],
    "certifications": [],
    "online_profiles": [{"label": "LinkedIn", "url": SYN_LINKEDIN}],
    "resume_references": [{"label": SYN_RESUME_LABEL, "path": "candidate_data/resumes/main.pdf"}],
    "reusable_answers": [],
    "application_preferences": {
        "work_authorization": "Authorized (synthetic)",
        "requires_sponsorship": False,
        "willing_to_relocate": True,
        "desired_locations": [],
        "employment_types": [],
        "salary_expectations": SYN_SALARY,
        "notice_period": SYN_NOTICE,
    },
}


def make_profile(**overrides) -> CandidateProfile:
    data = yaml.safe_load(yaml.safe_dump(PROFILE_DICT))
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key].update(value)
        else:
            data[key] = value
    return CandidateProfile.model_validate(data)


def make_field(label: str | None, control_type: str = "text", *, sequence: int = 1, status: str = "supported",
               required: str = "required", options: list[FieldOption] | None = None, sensitive: bool = False,
               name: str | None = None, element_id: str | None = None,
               issues: list[FieldIssue] | None = None) -> DiscoveredField:
    return DiscoveredField(
        field_id=f"field_discovery_test_{sequence}", sequence=sequence, control_type=control_type,
        html_type=control_type, label=label, label_source="label_for" if label else "none", name=name,
        element_id=element_id, form_index=0, required=required, required_evidence="required_attribute",
        options=options or [], visible=True, disabled=False, discovery_status=status, sensitive=sensitive,
        issues=issues or [],
    )


def make_report(*fields: DiscoveredField, status: str = "complete") -> DiscoveryReport:
    renumbered = [f.model_copy(update={"sequence": i, "field_id": f"field_discovery_test_{i}"})
                  for i, f in enumerate(fields, start=1)]
    return DiscoveryReport(
        discovery_id="discovery_test", requested_url="https://job-boards.greenhouse.io/x/jobs/1",
        final_url="https://job-boards.greenhouse.io/x/jobs/1", page_title="Test",
        discovered_at="2026-11-09T00:00:00Z", discovery_status=status, fields=renumbered,
    )


def map_one(field: DiscoveredField, profile: CandidateProfile | None = None) -> FieldMappingResult:
    return map_fields(make_report(field), profile or make_profile()).results[0]


def options(*labels: str) -> list[FieldOption]:
    return [FieldOption(label="Select...", is_placeholder=True), *[FieldOption(label=label) for label in labels]]


# --------------------------------------------------------------------------
# 1-4: label matching, aliases, normalization, control compatibility
# --------------------------------------------------------------------------


def test_exact_canonical_label_maps_with_high_confidence() -> None:
    result = map_one(make_field("Email", "email"))
    assert result.mapping_status == "matched"
    assert result.candidate_source_path == "personal_information.email"
    assert result.proposed_value == SYN_EMAIL
    assert result.confidence == "high" and result.match_basis == "canonical_label"
    assert result.manual_required is False and result.safety_classification == "standard"


def test_approved_alias_maps_with_medium_confidence() -> None:
    result = map_one(make_field("Desired Salary"))
    assert result.mapping_status == "matched"
    assert result.candidate_source_path == "application_preferences.salary_expectations"
    assert result.proposed_value == SYN_SALARY
    assert result.confidence == "medium" and result.match_basis == "approved_alias"


@pytest.mark.parametrize("label", ["EMAIL", "  email  ", "Email *", "email (optional)", "E-mail", "E-Mail Address"])
def test_case_whitespace_and_marker_normalization(label: str) -> None:
    result = map_one(make_field(label, "email"))
    assert result.mapping_status == "matched" and result.proposed_value == SYN_EMAIL


def test_normalizer_is_exact_not_fuzzy() -> None:
    assert normalize_label("  E-mail  Address *") == "e mail address"
    assert normalize_label(None) == "" and normalize_label("   ") == ""
    assert lookup_target(normalize_label("Emal")) is None  # typo: no fuzzy matching
    assert lookup_target(normalize_label("Your email address please")) is None  # no substring matching
    assert map_one(make_field("Emails")).mapping_status == "unmapped"


@pytest.mark.parametrize("label,control,source,value", [
    ("Full Name", "text", "personal_information.full_name", SYN_NAME),
    ("Email", "text", "personal_information.email", SYN_EMAIL),
    ("Phone", "tel", "personal_information.phone", SYN_PHONE),
    ("Phone", "text", "personal_information.phone", SYN_PHONE),
    ("City", "text", "location.city", SYN_CITY),
    ("Notice Period", "text", "application_preferences.notice_period", SYN_NOTICE),
    ("LinkedIn Profile", "url", "online_profiles[0].url", SYN_LINKEDIN),
    ("LinkedIn Profile", "text", "online_profiles[0].url", SYN_LINKEDIN),
])
def test_compatible_control_types(label: str, control: str, source: str, value: str) -> None:
    result = map_one(make_field(label, control))
    assert result.mapping_status == "matched"
    assert (result.candidate_source_path, result.proposed_value) == (source, value)


@pytest.mark.parametrize("label,control", [
    ("Email", "tel"), ("Email", "textarea"), ("Phone", "email"), ("City", "textarea"),
    ("City", "checkbox"), ("LinkedIn Profile", "file"), ("Resume/CV", "text"), ("Full Name", "radio_group"),
])
def test_incompatible_control_types_need_manual_handling(label: str, control: str) -> None:
    result = map_one(make_field(label, control))
    assert result.mapping_status == "manual_required" and result.manual_required
    assert result.proposed_value is None and result.confidence == "none"
    assert [issue.code for issue in result.issues] == ["incompatible_control"]


def test_choice_control_requires_exact_option_and_proposes_option_label() -> None:
    field = make_field("Country", "select", options=options("Elsewhere", "examplestan"))
    result = map_one(field)
    assert result.mapping_status == "matched" and result.value_kind == "option_label"
    assert result.proposed_value == "examplestan"  # the option's own label, never a guess

    miss = map_one(make_field("Country", "select", options=options("Elsewhere", "Otherland")))
    assert miss.mapping_status == "manual_required" and miss.proposed_value is None
    assert [issue.code for issue in miss.issues] == ["option_mismatch"]

    wrong_kind = map_one(make_field("Email", "select", options=options(SYN_EMAIL)))
    assert wrong_kind.mapping_status == "manual_required"  # select is not compatible with the email target


def test_duplicate_options_and_disabled_options_do_not_match() -> None:
    dup = make_field("Country", "select", options=options("Examplestan", "EXAMPLESTAN"))
    assert map_one(dup).mapping_status == "manual_required"
    disabled = make_field("Country", "select", options=[FieldOption(label="Examplestan", disabled=True)])
    assert map_one(disabled).mapping_status == "manual_required"


# --------------------------------------------------------------------------
# 6-7: missing, null, blank profile values
# --------------------------------------------------------------------------


@pytest.mark.parametrize("label,section,key", [
    ("Email", "personal_information", "email"),
    ("Phone", "personal_information", "phone"),
    ("City", "location", "city"),
    ("Desired Salary", "application_preferences", "salary_expectations"),
    ("Notice Period", "application_preferences", "notice_period"),
])
def test_null_profile_value_never_produces_a_blank_suggestion(label: str, section: str, key: str) -> None:
    data = {**PROFILE_DICT[section], key: None}
    result = map_one(make_field(label), make_profile(**{section: data}))
    assert result.mapping_status == "manual_required" and result.manual_required
    assert result.proposed_value is None and result.candidate_source_path is None
    assert result.confidence == "none" and [issue.code for issue in result.issues] == ["missing_value"]


def test_blank_value_that_bypassed_construction_is_still_not_proposed() -> None:
    profile = make_profile()
    profile.personal_information.email = "   "  # attribute assignment is not validated by pydantic
    result = map_one(make_field("Email", "email"), profile)
    assert result.mapping_status == "manual_required" and result.proposed_value is None


def test_missing_online_profile_and_resume_reference() -> None:
    profile = make_profile(online_profiles=[], resume_references=[])
    for field in (make_field("LinkedIn Profile", "url"), make_field("Resume/CV", "file")):
        result = map_one(field, profile)
        assert result.mapping_status == "manual_required" and result.proposed_value is None
        assert [issue.code for issue in result.issues] == ["missing_value"]


def test_online_profile_selected_by_exact_label_and_ambiguity_detected() -> None:
    profile = make_profile(online_profiles=[
        {"label": "GitHub", "url": "https://github.com/alex-example"},
        {"label": "linkedin", "url": SYN_LINKEDIN},
    ])
    linked = map_one(make_field("LinkedIn"), profile)
    assert linked.candidate_source_path == "online_profiles[1].url" and linked.proposed_value == SYN_LINKEDIN
    assert map_one(make_field("GitHub URL"), profile).candidate_source_path == "online_profiles[0].url"
    assert map_one(make_field("Portfolio"), profile).mapping_status == "manual_required"

    twin = make_profile(online_profiles=[
        {"label": "LinkedIn", "url": SYN_LINKEDIN}, {"label": "LinkedIn", "url": "https://www.linkedin.com/in/other"},
    ])
    ambiguous = map_one(make_field("LinkedIn Profile"), twin)
    assert ambiguous.mapping_status == "manual_required"
    assert [issue.code for issue in ambiguous.issues] == ["ambiguous_source"]


def test_first_and_last_name_map_from_their_own_profile_fields() -> None:
    profile = make_profile(personal_information={"first_name": "Alexa", "last_name": "Sample"})
    labels = ("First Name", "Given Name", "Last Name", "Surname")
    report = map_fields(make_report(*(make_field(label) for label in labels)), profile)
    got = [(r.mapping_status, r.candidate_source_path, r.proposed_value) for r in report.results]
    assert got == [("matched", "personal_information.first_name", "Alexa"),
                   ("matched", "personal_information.first_name", "Alexa"),
                   ("matched", "personal_information.last_name", "Sample"),
                   ("matched", "personal_information.last_name", "Sample")]


def test_first_and_last_name_are_never_split_from_full_name() -> None:
    report = map_fields(make_report(make_field("First Name"), make_field("Last Name")), make_profile())
    for result in report.results:  # profile has full_name only
        assert result.mapping_status == "manual_required" and result.proposed_value is None
    assert SYN_NAME.split()[0] not in report.model_dump_json()
    assert SYN_NAME.split()[-1] not in report.model_dump_json()


def test_preferred_first_name_stays_manual() -> None:
    profile = make_profile(personal_information={"first_name": "Alexa"})
    result = map_one(make_field("Preferred First Name"), profile)
    assert result.mapping_status == "manual_required" and result.proposed_value is None
    assert [issue.code for issue in result.issues] == ["no_profile_field"]


# --------------------------------------------------------------------------
# 8: unsupported controls
# --------------------------------------------------------------------------


@pytest.mark.parametrize("control", ["combobox", "unsupported"])
def test_unsupported_controls_stay_manual_even_with_a_mappable_label(control: str) -> None:
    result = map_one(make_field("Country", control, status="unsupported"))
    assert result.mapping_status == "unsupported" and result.manual_required
    assert result.proposed_value is None and result.candidate_source_path is None
    assert [issue.code for issue in result.issues] == ["unsupported_control"]


def test_date_year_input_stays_unsupported() -> None:
    result = map_one(make_field("Start date year", "unsupported", status="unsupported"))
    assert result.mapping_status == "unsupported" and result.proposed_value is None


def test_informational_fields_are_listed_not_dropped() -> None:
    report = map_fields(make_report(
        make_field("Submit application", "button", status="informational"),
        make_field(None, "hidden", status="informational"),
        make_field("Email", "email", sequence=3),
    ), make_profile())
    assert [r.mapping_status for r in report.results] == ["informational", "informational", "matched"]
    assert all(r.manual_required is False for r in report.results[:2])
    assert all(r.safety_classification == "informational" for r in report.results[:2])
    assert report.summary.informational == 2 and report.summary.required_unresolved == 0


# --------------------------------------------------------------------------
# 9-12: restricted fields
# --------------------------------------------------------------------------


def test_website_password_is_restricted_whatever_the_control_type() -> None:
    for control in ("text", "textarea", "email", "url", "combobox"):
        field = make_field("Website Password (if applicable)", control, status="restricted", sensitive=True)
        result = map_one(field)
        assert result.mapping_status == "restricted" and result.restricted_category == "credential"
        assert result.proposed_value is None and result.safety_classification == "restricted"
        assert [issue.code for issue in result.issues] == ["credential_field"]


def test_password_label_is_restricted_even_if_discovery_did_not_flag_it() -> None:
    result = map_one(make_field("Website Password (if applicable)", "text", status="supported"))
    assert result.mapping_status == "restricted" and result.restricted_category == "credential"
    by_name = map_one(make_field("Secret", "text", name="account_password"))
    assert by_name.mapping_status == "restricted"
    by_id = map_one(make_field("Code", "text", element_id="one_time_code"))
    assert by_id.mapping_status == "restricted"


def test_a_restricted_field_cannot_be_mapped_through_an_alias_or_answer() -> None:
    # "Website" is an approved alias, but the password label is not an exact alias and stays restricted.
    profile = make_profile(
        online_profiles=[{"label": "Website", "url": "https://alex.example.test/"}],
        reusable_answers=[{"question": "Website Password (if applicable)", "answer": "hunter2-synthetic",
                           "provenance": "user_supplied", "verification_status": "verified"}],
    )
    assert map_one(make_field("Website"), profile).mapping_status == "matched"
    result = map_one(make_field("Website Password (if applicable)"), profile)
    assert result.mapping_status == "restricted" and result.proposed_value is None
    assert "hunter2" not in result.model_dump_json()


@pytest.mark.parametrize("label,category", [
    ("Are you legally authorized to work in the United States?", "work_authorization"),
    ("Work Authorization", "work_authorization"),
    ("Do you have the right to work in this country?", "work_authorization"),
    ("Will you now or in the future require sponsorship?", "sponsorship"),
    ("Do you require visa sponsorship?", "sponsorship"),
    ("Citizenship", "citizenship_immigration"),
    ("What is your immigration status?", "citizenship_immigration"),
    ("Visa status", "citizenship_immigration"),
    ("Race", "race_ethnicity"),
    ("Ethnicity", "race_ethnicity"),
    ("Hispanic/Latino", "race_ethnicity"),
    ("Gender", "gender"),
    ("Sexual orientation", "gender"),
    ("Disability Status", "disability"),
    ("Veteran Status", "veteran"),
    ("Voluntary Self-Identification", "other_protected"),
    ("Date of Birth", "other_protected"),
    ("Religion", "other_protected"),
])
@pytest.mark.parametrize("control", ["select", "radio_group", "text"])
def test_protected_and_legal_fields_are_restricted(label: str, category: str, control: str) -> None:
    field = make_field(label, control, options=options("Yes", "No") if control != "text" else None)
    result = map_one(field)
    assert result.mapping_status == "restricted" and result.restricted_category == category
    assert result.proposed_value is None and result.candidate_source_path is None and result.manual_required


def test_supplied_authorization_and_sponsorship_facts_never_authorize_mapping() -> None:
    profile = make_profile()  # contains work_authorization and requires_sponsorship values
    report = map_fields(make_report(
        make_field("Work Authorization"), make_field("Do you require sponsorship?", "radio_group", sequence=2,
                                                      options=options("Yes", "No")),
    ), profile)
    assert [r.mapping_status for r in report.results] == ["restricted", "restricted"]
    assert "Authorized (synthetic)" not in report.model_dump_json()
    used = {r.candidate_source_path for r in map_fields(make_report(*[make_field(t.canonical and sorted(t.canonical)[0])
                                                                       for t in TARGETS]), profile).results}
    assert not used & FORBIDDEN_SOURCE_PATHS


def test_demographic_option_lists_make_a_vaguely_labelled_field_restricted() -> None:
    field = make_field("Please select one", "select", options=options("Male", "Female", "Prefer not to say"))
    assert classify_restricted(label="Please select one") is None
    assert map_one(field).restricted_category == "gender"
    race = make_field("Please select", "radio_group", options=options("Asian", "Black or African American", "Decline"))
    assert map_one(race).restricted_category == "race_ethnicity"
    veteran = make_field("Please select", "select", options=options("I am a protected veteran", "I am not"))
    assert map_one(veteran).restricted_category == "veteran"


def test_ordinary_fields_are_not_swept_up_by_the_restricted_rules() -> None:
    for label in ("Email", "Phone", "City", "Country", "LinkedIn Profile", "Resume/CV", "Notice Period",
                  "Desired Salary", "First Name", "Why do you want to work here?"):
        assert classify_restricted(label=label) is None, label


def test_registry_is_self_consistent_and_excludes_restricted_material() -> None:
    validate_registry()
    seen: set[str] = set()
    for target in TARGETS:
        assert target.source_path not in FORBIDDEN_SOURCE_PATHS
        for label in target.canonical | target.aliases:
            assert label not in seen and classify_restricted(label=label) is None
            seen.add(label)
    assert not seen & set(SCHEMA_GAP_LABELS)


def test_registry_paths_are_real_profile_paths() -> None:
    profile = make_profile()
    for target in TARGETS:
        head = target.source_path.split(".")[0]
        assert head in CandidateProfile.model_fields, target.target_id
        if target.kind == "scalar":
            node = profile
            for part in target.source_path.split("."):
                assert part in type(node).model_fields, target.source_path
                node = getattr(node, part)


# --------------------------------------------------------------------------
# 13-14: reusable answers
# --------------------------------------------------------------------------

QUESTION = "Why do you want to work here?"


def answer(**kwargs) -> dict:
    return {"question": QUESTION, "answer": "Because of the synthetic mission.", "provenance": "user_supplied",
            "verification_status": "verified", **kwargs}


def test_verified_reusable_answer_is_proposed_with_high_confidence() -> None:
    for provenance in ("user_supplied", "user_verified"):
        profile = make_profile(reusable_answers=[answer(provenance=provenance)])
        result = map_one(make_field(QUESTION, "textarea"), profile)
        assert result.mapping_status == "matched" and result.match_basis == "reusable_answer"
        assert result.confidence == "high" and result.candidate_source_path == "reusable_answers[0].answer"
        assert result.proposed_value == "Because of the synthetic mission."


def test_unverified_ai_generated_answer_is_never_proposed() -> None:
    profile = make_profile(reusable_answers=[answer(provenance="ai_generated", verification_status="unverified")])
    result = map_one(make_field(QUESTION, "textarea"), profile)
    assert result.mapping_status == "manual_required" and result.manual_required
    assert result.proposed_value is None and [i.code for i in result.issues] == ["unverified_answer"]
    assert "synthetic mission" not in result.model_dump_json()


def test_unverified_user_answer_is_not_proposed_and_a_verified_one_still_wins() -> None:
    unverified = make_profile(reusable_answers=[answer(verification_status="unverified")])
    assert map_one(make_field(QUESTION, "textarea"), unverified).mapping_status == "manual_required"
    both = make_profile(reusable_answers=[
        answer(provenance="ai_generated", verification_status="unverified", answer="AI text"),
        answer(answer="Human text", provenance="user_verified"),
    ])
    result = map_one(make_field(QUESTION, "textarea"), both)
    assert result.proposed_value == "Human text" and result.candidate_source_path == "reusable_answers[1].answer"


def test_conflicting_verified_answers_are_ambiguous() -> None:
    profile = make_profile(reusable_answers=[answer(answer="One"), answer(answer="Two")])
    result = map_one(make_field(QUESTION, "textarea"), profile)
    assert result.mapping_status == "manual_required" and [i.code for i in result.issues] == ["ambiguous_source"]
    same = make_profile(reusable_answers=[answer(answer="Same"), answer(answer="same")])
    assert map_one(make_field(QUESTION, "textarea"), same).mapping_status == "matched"


def test_reusable_answer_control_compatibility() -> None:
    profile = make_profile(reusable_answers=[answer(answer="Yes")])
    assert map_one(make_field(QUESTION, "checkbox"), profile).mapping_status == "manual_required"
    radio = make_field(QUESTION, "radio_group", options=options("Yes", "No"))
    assert map_one(radio, profile).proposed_value == "Yes"
    assert map_one(make_field(QUESTION, "radio_group", options=options("Maybe")), profile).mapping_status == "manual_required"


def test_answers_cannot_override_registry_or_unknown_labels_stay_unmapped() -> None:
    profile = make_profile(reusable_answers=[answer(question="Email", answer="other@example.test")])
    assert map_one(make_field("Email", "email"), profile).proposed_value == SYN_EMAIL
    unknown = map_one(make_field("What is your favourite colour?"))
    assert unknown.mapping_status == "unmapped" and unknown.manual_required
    assert [i.code for i in unknown.issues] == ["no_matching_rule"]


# --------------------------------------------------------------------------
# 15: resume reference without upload
# --------------------------------------------------------------------------


def test_resume_reference_is_identified_without_upload() -> None:
    result = map_one(make_field("Resume/CV", "file"))
    assert result.mapping_status == "matched" and result.value_kind == "artifact_reference"
    assert result.candidate_source_path == "resume_references[0]" and result.proposed_value == SYN_RESUME_LABEL
    assert "main.pdf" not in result.model_dump_json()  # the local path is not echoed
    assert [i.code for i in result.issues] == ["artifact_reference_only"]
    assert "Nothing is uploaded" in result.explanation


def test_several_resume_references_are_ambiguous_and_cover_letter_is_unmapped() -> None:
    profile = make_profile(resume_references=[{"label": "A", "path": "a.pdf"}, {"label": "B", "path": "b.pdf"}])
    result = map_one(make_field("Resume/CV", "file"), profile)
    assert result.mapping_status == "manual_required" and [i.code for i in result.issues] == ["ambiguous_source"]
    assert map_one(make_field("Cover Letter", "file")).mapping_status == "unmapped"


# --------------------------------------------------------------------------
# 16-17: duplicate, ambiguous, unknown
# --------------------------------------------------------------------------


def test_duplicate_labels_are_never_mapped() -> None:
    report = map_fields(make_report(make_field("Email", "email"), make_field(" email ", "text")), make_profile())
    assert all(r.mapping_status == "manual_required" for r in report.results)
    assert all([i.code for i in r.issues] == ["duplicate_label"] for r in report.results)


def test_discovery_ambiguous_fields_are_manual() -> None:
    field = make_field("Email", "email", status="ambiguous", issues=[FieldIssue(code="duplicate_label", message="x")])
    result = map_one(field)
    assert result.mapping_status == "manual_required" and "duplicate_label" in result.explanation
    unlabeled = map_one(make_field(None, "text", status="supported"))
    assert unlabeled.mapping_status == "manual_required" and [i.code for i in unlabeled.issues] == ["missing_label"]


def test_every_field_gets_exactly_one_result_in_order() -> None:
    fields = [make_field("Email", "email"), make_field("Mystery"), make_field("Gender"),
              make_field("Country", "combobox", status="unsupported"), make_field("Btn", "button", status="informational")]
    report = map_fields(make_report(*fields), make_profile())
    assert [r.field_id for r in report.results] == [f"field_discovery_test_{i}" for i in range(1, 6)]
    assert [r.mapping_status for r in report.results] == ["matched", "unmapped", "restricted", "unsupported", "informational"]
    assert sum(report.summary.model_dump().values()) - report.summary.required_unresolved == len(fields)


# --------------------------------------------------------------------------
# 18-19: explanation, evidence, confidence, report status
# --------------------------------------------------------------------------


def test_every_result_explains_itself_and_carries_evidence() -> None:
    report = map_fields(make_report(
        make_field("Email", "email"), make_field("Desired Salary", sequence=2), make_field("Gender", sequence=3),
        make_field("Mystery", sequence=4), make_field("Country", "combobox", sequence=5, status="unsupported"),
    ), make_profile())
    for result in report.results:
        assert result.explanation.strip()
        assert result.discovery_id == "discovery_test" and result.control_type
    matched = report.results[0]
    assert "canonical label" in matched.explanation and "personal_information.email" in matched.explanation
    assert matched.normalized_label == "email" and matched.target_id == "email"
    assert SYN_EMAIL not in matched.explanation  # values live only in proposed_value
    assert "approved alias" in report.results[1].explanation


def test_confidence_is_none_unless_matched() -> None:
    report = map_fields(make_report(
        make_field("Email", "email"), make_field("Gender", sequence=2), make_field("Mystery", sequence=3),
        make_field("Country", "combobox", sequence=4, status="unsupported"),
    ), make_profile(location={"city": None, "region": None, "country": None}))
    assert [r.confidence for r in report.results] == ["high", "none", "none", "none"]


def test_report_status_and_required_summary() -> None:
    all_ok = map_fields(make_report(make_field("Email", "email"), make_field("Phone", "tel", sequence=2)), make_profile())
    assert all_ok.mapping_status == "complete" and all_ok.summary.required_unresolved == 0
    mixed = map_fields(make_report(make_field("Email", "email"), make_field("Mystery", required="required", sequence=2),
                                   make_field("Other", required="optional", sequence=3)), make_profile())
    assert mixed.mapping_status == "partial" and mixed.summary.required_unresolved == 1
    assert mixed.summary.matched == 1 and mixed.summary.unmapped == 2
    assert map_fields(make_report(), make_profile()).mapping_status == "partial"


@pytest.mark.parametrize("status", ["blocked", "failed"])
def test_unusable_discovery_blocks_mapping(status: str) -> None:
    report = map_fields(make_report(status=status), make_profile())
    assert report.mapping_status == "blocked" and report.results == []
    assert [i.code for i in report.issues] == ["discovery_not_usable"]
    forced = map_fields(make_report(make_field("Email", "email"), status=status), make_profile())
    assert forced.results[0].mapping_status == "manual_required" and forced.results[0].proposed_value is None


def test_result_model_rejects_inconsistent_states() -> None:
    base = dict(discovery_id="d", field_id="f", field_label="Email", control_type="email", required_status="required",
                explanation="x")
    with pytest.raises(ValidationError):
        FieldMappingResult(**base, mapping_status="matched", manual_required=False, confidence="high",
                           match_basis="canonical_label", candidate_source_path="p", proposed_value="  ")
    with pytest.raises(ValidationError):
        FieldMappingResult(**base, mapping_status="manual_required", manual_required=True, proposed_value="v")
    with pytest.raises(ValidationError):
        FieldMappingResult(**base, mapping_status="restricted", manual_required=True)
    with pytest.raises(ValidationError):
        FieldMappingResult(**base, mapping_status="unmapped", manual_required=False)
    with pytest.raises(ValidationError):
        FieldMappingResult(**base, mapping_status="unmapped", manual_required=True, confidence="high")


# --------------------------------------------------------------------------
# 20-24: transience, no mutation, no browser, no logging, malformed input
# --------------------------------------------------------------------------


def write_profile(path: Path, profile: CandidateProfile | None = None) -> Path:
    ProfileService().save(path, profile or make_profile())
    return path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_mapping_does_not_modify_the_profile_object_or_file(tmp_path: Path) -> None:
    path = write_profile(tmp_path / "profile.yaml")
    before_file = digest(path)
    service = FieldMappingService(path)
    profile = service._profiles.load(path)
    snapshot = profile.model_dump()
    report = make_report(make_field("Email", "email"), make_field("Resume/CV", "file", sequence=2),
                         make_field(QUESTION, "textarea", sequence=3))
    map_fields(report, profile)
    service.map(report)
    assert profile.model_dump() == snapshot
    assert digest(path) == before_file
    assert sorted(p.name for p in tmp_path.iterdir()) == ["profile.yaml"]  # no temp or result files


def test_mapping_writes_no_files_and_leaves_sqlite_untouched(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "jobs.sqlite3"
    JobRepository(db_path)
    before_db = digest(db_path)
    profile_dir = tmp_path / "profile"
    profile_path = write_profile(profile_dir / "profile.yaml")
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    FieldMappingService(profile_path).map(make_report(make_field("Email", "email"), make_field("Gender", sequence=2)))
    assert list(workdir.iterdir()) == []
    assert digest(db_path) == before_db
    assert sorted(p.name for p in profile_dir.iterdir()) == ["profile.yaml"]


def test_service_keeps_no_state_between_calls(tmp_path: Path) -> None:
    path = write_profile(tmp_path / "profile.yaml")
    service = FieldMappingService(path)
    first = service.map(make_report(make_field("Email", "email")))
    ProfileService().update(path, {"personal_information": {"email": "new@example.test"}})
    second = service.map(make_report(make_field("Email", "email")))
    assert first.results[0].proposed_value == SYN_EMAIL and second.results[0].proposed_value == "new@example.test"
    assert first.mapping_id != second.mapping_id
    assert set(vars(service)) == {"_profile_path", "_profiles"}


def test_mapping_package_has_no_browser_io_logging_or_persistence() -> None:
    package = Path(main_module.__file__).parent / "field_mapping"
    forbidden_imports = {"playwright", "sqlite3", "logging", "requests", "httpx", "urllib3", "socket", "subprocess",
                         "shutil", "tempfile", "pickle", "json", "app.browser", "app.job_intelligence",
                         "app.form_discovery.dom_scan", "app.form_discovery.service"}
    forbidden_calls = {"open", "print", "write_text", "write_bytes", "mkdir", "unlink", "rename", "replace",
                       "click", "fill", "goto", "set_input_files", "evaluate", "dump", "safe_dump"}
    for source in package.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                names = []
            for name in names:
                assert not any(name == bad or name.startswith(bad + ".") for bad in forbidden_imports), (source.name, name)
            if isinstance(node, ast.Call):
                func = node.func
                called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                assert called not in forbidden_calls, (source.name, called)


def test_candidate_values_are_not_logged(tmp_path: Path, caplog) -> None:
    path = write_profile(tmp_path / "profile.yaml")
    with caplog.at_level(logging.DEBUG):
        report = FieldMappingService(path).map(make_report(make_field("Email", "email"), make_field("Phone", "tel", sequence=2)))
    assert report.results[0].proposed_value == SYN_EMAIL
    assert caplog.records == [] and SYN_EMAIL not in caplog.text and SYN_PHONE not in caplog.text


@pytest.mark.parametrize("report,profile", [
    (None, make_profile()), ({"discovery_id": "x"}, make_profile()), ("report", make_profile()),
    (make_report(), None), (make_report(), PROFILE_DICT), (make_report(), "profile"),
])
def test_malformed_inputs_are_rejected(report, profile) -> None:
    with pytest.raises(MappingInputError):
        map_fields(report, profile)


def test_discovery_contract_validation_rejects_malformed_reports() -> None:
    with pytest.raises(ValidationError):
        DiscoveryReport.model_validate({"discovery_id": "x"})
    with pytest.raises(ValidationError):
        DiscoveryReport.model_validate({**make_report().model_dump(mode="json"), "unexpected": True})


def test_service_reports_missing_and_invalid_profiles_without_leaking_values(tmp_path: Path) -> None:
    report = make_report(make_field("Email", "email"))
    with pytest.raises(MappingProfileNotFoundError):
        FieldMappingService(tmp_path / "absent.yaml").map(report)

    broken = tmp_path / "broken.yaml"
    broken.write_text("profile_version: 1\npersonal_information: {email: not-an-email-synthetic-secret}\n", encoding="utf-8")
    with pytest.raises(MappingProfileInvalidError) as invalid:
        FieldMappingService(broken).map(report)
    assert "not-an-email-synthetic-secret" not in str(invalid.value)
    assert invalid.value.__cause__ is None and invalid.value.__suppress_context__

    malformed = tmp_path / "malformed.yaml"
    malformed.write_text("profile_version: [unclosed", encoding="utf-8")
    with pytest.raises(MappingProfileInvalidError):
        FieldMappingService(malformed).map(report)


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path: Path, monkeypatch) -> TestClient:
    profile_path = write_profile(tmp_path / "profile.yaml")
    monkeypatch.setattr(main_module, "field_mapping_service", FieldMappingService(profile_path))
    monkeypatch.setattr(main_module, "job_repository", JobRepository(tmp_path / "jobs.sqlite3"))
    return TestClient(main_module.app)


def test_api_returns_a_transient_mapping_report(client: TestClient) -> None:
    report = make_report(make_field("Email", "email"), make_field("Website Password (if applicable)", sequence=2,
                                                                  status="restricted", sensitive=True),
                         make_field("Mystery", sequence=3))
    response = client.post("/field-mappings", json=report.model_dump(mode="json"))
    assert response.status_code == 200
    body = response.json()
    assert body["discovery_id"] == "discovery_test" and body["mapping_status"] == "partial"
    assert [r["mapping_status"] for r in body["results"]] == ["matched", "restricted", "unmapped"]
    assert body["results"][0]["proposed_value"] == SYN_EMAIL
    assert body["results"][1]["proposed_value"] is None
    assert client.get(f"/field-mappings/{body['mapping_id']}").status_code in {404, 405}  # nothing is stored


def test_api_rejects_malformed_body_and_reports_profile_problems(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    assert client.post("/field-mappings", json={"discovery_id": "x"}).status_code == 422
    assert client.post("/field-mappings", json={**make_report().model_dump(mode="json"), "extra": 1}).status_code == 422

    body = make_report(make_field("Email", "email")).model_dump(mode="json")
    monkeypatch.setattr(main_module, "field_mapping_service", FieldMappingService(tmp_path / "absent.yaml"))
    assert client.post("/field-mappings", json=body).status_code == 404

    bad = tmp_path / "bad.yaml"
    bad.write_text("profile_version: 1\npersonal_information: {email: nope-synthetic-secret}\n", encoding="utf-8")
    monkeypatch.setattr(main_module, "field_mapping_service", FieldMappingService(bad))
    response = client.post("/field-mappings", json=body)
    assert response.status_code == 409 and "nope-synthetic-secret" not in response.text
