"""Milestone 7 tests: transient human review and approval of field mappings.

No browser is used and nothing is persisted. Candidate data here is synthetic.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import pytest
import yaml
from fastapi.testclient import TestClient

import app.main as main_module
from app.candidate_profile.models import CandidateProfile
from app.field_mapping import aliases
from app.field_mapping.mapper import map_fields as real_map_fields
from app.form_discovery.models import DiscoveredField, DiscoveryReport, FieldOption
from app.mapping_review import digest
from app.mapping_review.models import ApprovalArtifact, DecisionRequest
from app.mapping_review.service import (
    ApprovalVerificationError,
    DecisionConflictError,
    DecisionInvalidError,
    DecisionNotAllowedError,
    MappingReviewService,
    ReviewExpiredError,
    ReviewIncompleteError,
    ReviewInvalidatedError,
    ReviewNotFoundError,
    ReviewSealedError,
    ReviewStartError,
)

SYN_NAME, SYN_EMAIL, SYN_PHONE = "Alex Example", "alex@example.test", "+1 555 0100"
SYN_COUNTRY, SYN_AUTH, SYN_AI_ANSWER = "Examplestan", "Authorized (synthetic)", "AI draft answer (synthetic)"
SYN_PASSWORD_HINT = "hunter2-synthetic"

PROFILE_DICT = {
    "profile_version": 1,
    "personal_information": {"full_name": SYN_NAME, "email": SYN_EMAIL, "phone": SYN_PHONE},
    "location": {"city": "Springfield", "region": "Exampleshire", "country": SYN_COUNTRY},
    "professional_summary": None,
    "employment_history": [], "education": [], "skills": [], "certifications": [],
    "online_profiles": [],
    "resume_references": [{"label": "Main resume", "path": "candidate_data/resumes/main.pdf"}],
    "reusable_answers": [{
        "question": "Why do you want to work here?", "answer": SYN_AI_ANSWER,
        "provenance": "ai_generated", "verification_status": "unverified",
    }],
    "application_preferences": {
        "work_authorization": SYN_AUTH, "requires_sponsorship": False, "willing_to_relocate": True,
        "desired_locations": [], "employment_types": [], "salary_expectations": None, "notice_period": None,
    },
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 9, 12, 0, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: int) -> None:
        self.now += timedelta(**kwargs)


def write_profile(path: Path, mutate=None) -> Path:
    data = copy.deepcopy(PROFILE_DICT)
    if mutate:
        mutate(data)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def field(seq: int, label: str | None, control: str = "text", *, did: str, status: str = "supported",
          sensitive: bool = False, options: list[FieldOption] | None = None) -> DiscoveredField:
    return DiscoveredField(
        field_id=f"field_{did}_{seq}", sequence=seq, control_type=control, html_type=control, label=label,
        label_source="label_for" if label else "none", name=None, element_id=None, form_index=0,
        required="required", required_evidence="required_attribute", options=options or [], visible=True,
        disabled=False, discovery_status=status, sensitive=sensitive,
    )


def fid(did: str, seq: int) -> str:
    return f"field_{did}_{seq}"


def make_report(did: str = "discovery_rev1", status: str = "complete") -> DiscoveryReport:
    sel = [FieldOption(label="Select...", is_placeholder=True), FieldOption(label="Yes"), FieldOption(label="No")]
    country = [FieldOption(label="Select...", is_placeholder=True), FieldOption(label=SYN_COUNTRY),
               FieldOption(label="Otherland")]
    fields = [
        field(1, "Email", "email", did=did),
        field(2, "Full Name", "text", did=did),
        field(3, "Phone", "tel", did=did),
        field(4, "Website Password (if applicable)", "text", did=did, status="restricted", sensitive=True),
        field(5, "Are you legally authorized to work in the US?", "select", did=did, options=sel),
        field(6, "City", "combobox", did=did, status="unsupported"),
        field(7, "Cover Letter", "textarea", did=did),
        field(8, "First Name", "text", did=did),
        field(9, None, "hidden", did=did, status="informational"),
        field(10, "Resume/CV", "file", did=did),
        field(11, "Country", "select", did=did, options=country),
        field(12, "Why do you want to work here?", "textarea", did=did),
    ]
    return DiscoveryReport(
        discovery_id=did, requested_url="https://job-boards.greenhouse.io/x/jobs/1",
        final_url="https://job-boards.greenhouse.io/x/jobs/1", page_title="Test",
        discovered_at="2026-11-09T00:00:00Z", discovery_status=status, fields=fields,
    )


EMAIL, NAME, PHONE, PASSWORD, WORKAUTH, CITY, COVER, FIRST, HIDDEN, RESUME, COUNTRY, WHY = range(1, 13)
MATCHED = [EMAIL, NAME, PHONE, RESUME, COUNTRY]


@pytest.fixture
def profile_path(tmp_path: Path) -> Path:
    return write_profile(tmp_path / "profile.yaml")


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def service(profile_path: Path, clock: Clock) -> MappingReviewService:
    return MappingReviewService(profile_path, clock=clock)


@pytest.fixture
def client(service: MappingReviewService, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(main_module, "mapping_review_service", service)
    return TestClient(main_module.app)


def start(client: TestClient, did: str = "discovery_rev1") -> dict:
    response = client.post("/reviews", content=make_report(did).model_dump_json(),
                           headers={"content-type": "application/json"})
    assert response.status_code == 201, response.text
    return response.json()


def decide(client: TestClient, review: dict, seq: int, action: str, value: str | None = None):
    body = {"action": action} | ({"value": value} if value is not None else {})
    return client.post(f"/reviews/{review['review_id']}/fields/{fid(review['discovery_id'], seq)}/decision", json=body)


def approve_all(client: TestClient, review: dict) -> None:
    for seq in MATCHED:
        assert decide(client, review, seq, "approve").status_code == 200


def by_seq(view: dict, seq: int) -> dict:
    return next(f for f in view["fields"] if f["field_id"].endswith(f"_{seq}"))


def get_json(client: TestClient, review: dict) -> dict:
    return client.get(f"/reviews/{review['review_id']}").json()


# --------------------------------------------------------------------------
# 1-5: the review screen
# --------------------------------------------------------------------------


def test_review_screen_renders_and_shows_every_discovered_field(client: TestClient) -> None:
    review = start(client)
    page = client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"})
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    for seq in range(1, 13):
        assert fid("discovery_rev1", seq) in page.text, f"field {seq} missing from the screen"
    for heading in ("Proposed mappings", "Approved mappings", "Rejected mappings", "Manual handling required",
                    "Unmapped fields", "Unsupported controls", "Restricted fields"):
        assert heading in page.text
    assert len(get_json(client, review)["fields"]) == 12


def test_proposed_values_sources_confidence_and_explanations_are_visible(client: TestClient) -> None:
    review = start(client)
    page = client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"}).text
    for expected in (SYN_EMAIL, SYN_NAME, SYN_PHONE, SYN_COUNTRY, "personal_information.email", "location.country",
                     "canonical label", "high", "Explanation", "Resume/CV"):
        assert expected in page
    email = by_seq(get_json(client, review), EMAIL)
    assert email["proposed_value"] == SYN_EMAIL
    assert email["candidate_source_path"] == "personal_information.email"
    assert email["confidence"] == "high" and email["match_basis"] == "canonical_label"
    assert email["explanation"] and email["control_type"] == "email" and email["required_status"] == "required"
    assert email["review_status"] == "pending" and "approve" in email["allowed_actions"]


def test_restricted_fields_do_not_expose_candidate_values(client: TestClient) -> None:
    review = start(client)
    view = get_json(client, review)
    for seq in (PASSWORD, WORKAUTH):
        item = by_seq(view, seq)
        assert item["review_status"] == "restricted" and item["proposed_value"] is None
        assert item["candidate_source_path"] is None and item["allowed_actions"] == []
    page = client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"}).text
    raw = client.get(f"/reviews/{review['review_id']}").text
    for leak in (SYN_AUTH, SYN_PASSWORD_HINT, "application_preferences.work_authorization"):
        assert leak not in page and leak not in raw


def test_html_output_is_escaped(client: TestClient, service: MappingReviewService) -> None:
    report = make_report("discovery_xss")
    report.fields[6] = field(7, "<script>alert(1)</script>", "textarea", did="discovery_xss")
    review = service.start(report)
    page = client.get(f"/reviews/{review.review_id}", headers={"accept": "text/html"}).text
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


# --------------------------------------------------------------------------
# 6-13: decisions
# --------------------------------------------------------------------------


@pytest.mark.parametrize("action", ["approve", "reject", "manual", "reopen"])
@pytest.mark.parametrize("seq", [PASSWORD, WORKAUTH])
def test_restricted_fields_accept_no_decision(client: TestClient, seq: int, action: str) -> None:
    review = start(client)
    assert decide(client, review, seq, action).status_code == 409
    assert decide(client, review, seq, "correct", "anything").status_code == 409
    assert by_seq(get_json(client, review), seq)["review_status"] == "restricted"


def test_unsupported_control_cannot_be_approved_into_automation(client: TestClient) -> None:
    review = start(client)
    # "City" is a canonical label, but the control is a combobox and stays manual.
    for action in ("approve", "manual", "reject"):
        response = decide(client, review, CITY, action)
        assert response.status_code == 409 and "unsupported" in response.json()["detail"].lower()
    assert decide(client, review, CITY, "correct", "Springfield").status_code == 409
    assert by_seq(get_json(client, review), CITY)["review_status"] == "unsupported"


def test_approval_cannot_bypass_unsupported_safeguard_even_if_mapping_lied(
        profile_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Defence in depth: a 'matched' result for a combobox is still ineligible."""
    def lying_mapper(report, profile):
        mapping = real_map_fields(report, profile)
        results = [r.model_copy(update={
            "mapping_status": "matched", "proposed_value": "Springfield", "candidate_source_path": "location.city",
            "confidence": "high", "match_basis": "canonical_label", "manual_required": False,
            "explanation": "forged"}) if r.control_type == "combobox" else r for r in mapping.results]
        return mapping.model_copy(update={"results": results})

    monkeypatch.setattr("app.mapping_review.service.map_fields", lying_mapper)
    svc = MappingReviewService(profile_path)
    review = svc.start(make_report())
    with pytest.raises(DecisionNotAllowedError):
        svc.decide(review.review_id, fid("discovery_rev1", CITY), DecisionRequest(action="approve"))


def test_eligible_mapping_can_be_approved(client: TestClient) -> None:
    review = start(client)
    response = decide(client, review, EMAIL, "approve")
    assert response.status_code == 200
    item = by_seq(response.json(), EMAIL)
    assert item["review_status"] == "approved" and item["approved_value"] == SYN_EMAIL
    assert item["value_source"] == "candidate_profile" and item["allowed_actions"] == ["reopen"]


def test_eligible_mapping_can_be_rejected_and_is_not_approved(client: TestClient) -> None:
    review = start(client)
    item = by_seq(decide(client, review, EMAIL, "reject").json(), EMAIL)
    assert item["review_status"] == "rejected" and item["approved_value"] is None
    for seq in MATCHED:
        if seq != EMAIL:
            decide(client, review, seq, "approve")
    artifact = client.post(f"/reviews/{review['review_id']}/complete").json()
    assert fid("discovery_rev1", EMAIL) not in [f["field_id"] for f in artifact["approved_fields"]]
    assert {"field_id": fid("discovery_rev1", EMAIL), "field_label": "Email", "control_type": "email",
            "reason": "rejected_by_user"} in artifact["not_approved_fields"]


def test_eligible_value_can_be_corrected_and_is_labelled_user_provided(client: TestClient) -> None:
    review = start(client)
    response = decide(client, review, PHONE, "correct", " +1 555 0199 ")
    assert response.status_code == 200
    item = by_seq(response.json(), PHONE)
    assert item["review_status"] == "user_corrected" and item["approved_value"] == "+1 555 0199"
    assert item["value_source"] == "user_provided_for_this_application"
    assert item["proposed_value"] == SYN_PHONE  # the original proposal stays visible and separate
    page = client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"}).text
    assert "user-provided for this application only" in page


@pytest.mark.parametrize("seq,value", [
    (EMAIL, "not-an-email"), (PHONE, "abc"), (NAME, "   "), (NAME, "x" * 256), (NAME, "bad\x00value"),
    (COUNTRY, "Atlantis"), (RESUME, "other.pdf"), (NAME, SYN_NAME), (COUNTRY, SYN_COUNTRY),
])
def test_invalid_corrections_are_rejected_without_echoing_the_value(client: TestClient, seq: int, value: str) -> None:
    review = start(client)
    response = decide(client, review, seq, "correct", value)
    assert response.status_code == 422
    assert value.strip() == "" or value not in response.text
    assert by_seq(get_json(client, review), seq)["review_status"] == "pending"


def test_select_correction_must_equal_an_enabled_option(client: TestClient) -> None:
    review = start(client)
    item = by_seq(decide(client, review, COUNTRY, "correct", "otherland").json(), COUNTRY)
    assert item["approved_value"] == "Otherland"  # the option's own label


def test_corrections_never_modify_the_candidate_profile(client: TestClient, profile_path: Path) -> None:
    before = hashlib.sha256(profile_path.read_bytes()).hexdigest()
    mtime = profile_path.stat().st_mtime_ns
    review = start(client)
    decide(client, review, PHONE, "correct", "+1 555 0199")
    decide(client, review, NAME, "correct", "Someone Else")
    for seq in (EMAIL, RESUME, COUNTRY):
        decide(client, review, seq, "approve")
    assert client.post(f"/reviews/{review['review_id']}/complete").status_code == 200
    assert hashlib.sha256(profile_path.read_bytes()).hexdigest() == before
    assert profile_path.stat().st_mtime_ns == mtime
    assert yaml.safe_load(profile_path.read_text())["personal_information"]["full_name"] == SYN_NAME


def test_unverified_ai_generated_answer_is_unavailable_for_approval(client: TestClient) -> None:
    review = start(client)
    item = by_seq(get_json(client, review), WHY)
    assert item["review_status"] == "manual_required" and item["proposed_value"] is None
    assert SYN_AI_ANSWER not in client.get(f"/reviews/{review['review_id']}").text
    assert decide(client, review, WHY, "approve").status_code == 409
    assert decide(client, review, WHY, "correct", "My own answer").status_code == 409


def test_missing_values_and_unknown_fields_require_manual_handling(client: TestClient, tmp_path: Path,
                                                                    service: MappingReviewService) -> None:
    write_profile(tmp_path / "profile.yaml", lambda d: d["personal_information"].update(phone=None))
    review = start(client)
    phone = by_seq(get_json(client, review), PHONE)
    assert phone["review_status"] == "manual_required" and phone["proposed_value"] is None
    assert decide(client, review, PHONE, "approve").status_code == 409
    assert by_seq(get_json(client, review), COVER)["review_status"] == "unmapped"
    assert by_seq(get_json(client, review), FIRST)["review_status"] == "manual_required"
    assert decide(client, review, COVER, "correct", "text").status_code == 409


def test_artifact_reference_cannot_be_corrected_with_text(client: TestClient) -> None:
    review = start(client)
    assert "correct" not in by_seq(get_json(client, review), RESUME)["allowed_actions"]
    assert decide(client, review, RESUME, "correct", "x.pdf").status_code == 422
    assert decide(client, review, RESUME, "approve").status_code == 200


def test_decision_requests_are_validated_server_side(client: TestClient) -> None:
    review = start(client)
    url = f"/reviews/{review['review_id']}/fields/{fid('discovery_rev1', EMAIL)}/decision"
    assert client.post(url, json={"action": "approve", "value": "x"}).status_code == 422
    assert client.post(url, json={"action": "approve", "mapping_status": "matched"}).status_code == 422
    assert client.post(url, json={"action": "force"}).status_code == 422
    assert client.post(url, json={"action": "approve", "approved": True}).status_code == 422
    assert client.post(f"/reviews/{review['review_id']}/fields/nope/decision", json={"action": "approve"}).status_code == 404
    assert by_seq(get_json(client, review), EMAIL)["review_status"] == "pending"


# --------------------------------------------------------------------------
# 21: duplicate and conflicting decisions
# --------------------------------------------------------------------------


def test_duplicate_and_conflicting_decisions(client: TestClient) -> None:
    review = start(client)
    first = by_seq(decide(client, review, EMAIL, "approve").json(), EMAIL)
    again = decide(client, review, EMAIL, "approve")
    assert again.status_code == 200 and by_seq(again.json(), EMAIL)["decided_at"] == first["decided_at"]
    assert decide(client, review, EMAIL, "reject").status_code == 409
    assert decide(client, review, EMAIL, "correct", "b@example.test").status_code == 409
    assert decide(client, review, EMAIL, "reopen").status_code == 200
    assert by_seq(get_json(client, review), EMAIL)["review_status"] == "pending"
    assert decide(client, review, EMAIL, "reopen").status_code == 409  # nothing to reopen
    assert by_seq(decide(client, review, EMAIL, "reject").json(), EMAIL)["review_status"] == "rejected"


def test_decisions_are_refused_after_completion(client: TestClient) -> None:
    review = start(client)
    approve_all(client, review)
    assert client.post(f"/reviews/{review['review_id']}/complete").status_code == 200
    assert decide(client, review, EMAIL, "reopen").status_code == 409
    assert decide(client, review, EMAIL, "reject").status_code == 409
    assert by_seq(get_json(client, review), EMAIL)["review_status"] == "approved"


# --------------------------------------------------------------------------
# 14, 22, 23: status, summary, completion
# --------------------------------------------------------------------------


def test_status_and_summary_calculations(client: TestClient) -> None:
    review = start(client)
    assert review["review_status"] == "pending"
    s = review["summary"]
    assert (s["total_fields"], s["eligible"], s["pending"], s["approved"]) == (12, 5, 5, 0)
    assert (s["restricted"], s["unsupported"], s["unmapped"], s["manual_required"], s["informational"]) == (2, 1, 1, 2, 1)
    assert s["ready_to_complete"] is False

    decide(client, review, EMAIL, "approve")
    decide(client, review, NAME, "correct", "Alexandra Example")
    decide(client, review, PHONE, "reject")
    view = get_json(client, review)
    s = view["summary"]
    assert view["review_status"] == "partially_reviewed"
    assert (s["approved"], s["corrected"], s["rejected"], s["pending"], s["ready_to_complete"]) == (1, 1, 1, 2, False)

    decide(client, review, RESUME, "manual")
    decide(client, review, COUNTRY, "approve")
    view = get_json(client, review)
    s = view["summary"]
    assert view["review_status"] == "partially_reviewed"  # all resolved but not yet completed
    assert (s["pending"], s["manual_chosen"], s["ready_to_complete"]) == (0, 1, True)
    assert s["eligible"] == s["approved"] + s["corrected"] + s["rejected"] + s["manual_chosen"]

    assert client.post(f"/reviews/{review['review_id']}/complete").status_code == 200
    assert get_json(client, review)["review_status"] == "complete"


def test_incomplete_review_cannot_be_completed(client: TestClient, service: MappingReviewService) -> None:
    review = start(client)
    decide(client, review, EMAIL, "approve")
    response = client.post(f"/reviews/{review['review_id']}/complete")
    assert response.status_code == 409 and "4 eligible" in response.json()["detail"]
    assert get_json(client, review)["approval"] is None
    with pytest.raises(ReviewIncompleteError):
        service.complete(review["review_id"])


def test_blocked_discovery_cannot_be_completed(service: MappingReviewService) -> None:
    review = service.start(make_report(status="blocked"))
    assert review.mapping_status == "blocked" and review.summary.ready_to_complete is False
    with pytest.raises(ReviewIncompleteError):
        service.complete(review.review_id)


def test_restricted_and_unsupported_fields_stay_visible_after_completion(client: TestClient) -> None:
    review = start(client)
    approve_all(client, review)
    artifact = client.post(f"/reviews/{review['review_id']}/complete").json()
    page = client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"}).text
    assert "Review complete" in page
    for label in ("Website Password (if applicable)", "Are you legally authorized", "City"):
        assert label in page
    reasons = {f["field_id"]: f["reason"] for f in artifact["not_approved_fields"]}
    assert reasons[fid("discovery_rev1", PASSWORD)] == "restricted"
    assert reasons[fid("discovery_rev1", WORKAUTH)] == "restricted"
    assert reasons[fid("discovery_rev1", CITY)] == "unsupported"
    assert len(artifact["approved_fields"]) + len(artifact["not_approved_fields"]) == artifact["total_fields"] == 12
    blob = str(artifact)
    assert SYN_AUTH not in blob and SYN_AI_ANSWER not in blob


# --------------------------------------------------------------------------
# 15-19: digest, invalidation, integrity
# --------------------------------------------------------------------------


def test_snapshot_digest_is_deterministic_and_sensitive(profile_path: Path) -> None:
    profile = CandidateProfile.model_validate(PROFILE_DICT)
    report = make_report()
    mapping = real_map_fields(report, profile)
    kwargs = dict(discovery_id=report.discovery_id, profile_fp=digest.profile_fingerprint(profile),
                  rules_version=digest.mapping_rules_version(), fields=report.fields, results=mapping.results)
    first = digest.snapshot_digest(**kwargs)
    assert first == digest.snapshot_digest(**kwargs)
    assert first == digest.snapshot_digest(**(kwargs | {"results": list(reversed(mapping.results))}))
    # A second mapping run has a new mapping_id/mapped_at but the same reviewed state.
    again = real_map_fields(report, profile)
    assert again.mapping_id != mapping.mapping_id
    assert digest.snapshot_digest(**(kwargs | {"results": again.results})) == first
    # Any change to the reviewed state changes the digest.
    changed_result = [r.model_copy(update={"explanation": "different"}) if i == 0 else r
                      for i, r in enumerate(mapping.results)]
    assert digest.snapshot_digest(**(kwargs | {"results": changed_result})) != first
    assert digest.snapshot_digest(**(kwargs | {"discovery_id": "discovery_other"})) != first
    assert digest.snapshot_digest(**(kwargs | {"profile_fp": "0" * 64})) != first
    assert digest.snapshot_digest(**(kwargs | {"rules_version": "rules-other"})) != first
    other_profile = copy.deepcopy(PROFILE_DICT)
    other_profile["personal_information"]["email"] = "other@example.test"
    assert digest.profile_fingerprint(CandidateProfile.model_validate(other_profile)) != kwargs["profile_fp"]


def test_two_reviews_of_the_same_report_share_a_digest_but_differ_by_discovery(service: MappingReviewService) -> None:
    a1, a2 = service.start(make_report("discovery_same")), service.start(make_report("discovery_same"))
    b = service.start(make_report("discovery_diff"))
    assert a1.snapshot_digest == a2.snapshot_digest  # same discovery, profile, rules and fields
    assert a2.snapshot_digest != b.snapshot_digest  # a different discovery id never shares a digest
    assert service.view(a1.review_id).snapshot_digest is None  # superseded and wiped


def complete_review(client: TestClient, did: str = "discovery_rev1") -> tuple[dict, dict]:
    review = start(client, did)
    approve_all(client, review)
    response = client.post(f"/reviews/{review['review_id']}/complete")
    assert response.status_code == 200
    return review, response.json()


def verify(client: TestClient, review_id: str, artifact: dict):
    return client.post(f"/reviews/{review_id}/verify", json=artifact)


def test_valid_approval_verifies(client: TestClient, service: MappingReviewService) -> None:
    review, artifact = complete_review(client)
    response = verify(client, review["review_id"], artifact)
    assert response.status_code == 200 and response.json()["valid"] is True
    assert service.verify(ApprovalArtifact.model_validate(artifact)).reason == "valid"
    assert artifact["token"].startswith("v1.") and len(artifact["approved_fields"]) == 5
    assert artifact["snapshot_digest"] == review["snapshot_digest"]
    # The completion call is idempotent and returns the same artifact.
    assert client.post(f"/reviews/{review['review_id']}/complete").json() == artifact


def test_html_verify_button_reports_success(client: TestClient) -> None:
    review, _ = complete_review(client)
    page = client.post(f"/reviews/{review['review_id']}/verify",
                       content=b"", headers={"content-type": "application/x-www-form-urlencoded"})
    assert page.status_code == 200 and "Approval verified" in page.text


@pytest.mark.parametrize("mutate", [
    lambda a: a["approved_fields"][0].update(approved_value="evil@example.test"),
    lambda a: a["approved_fields"].pop(),
    lambda a: a.update(approved_fields=a["approved_fields"] + a["not_approved_fields"][:0] + [
        dict(a["approved_fields"][0], field_id="field_discovery_rev1_6")]),
    lambda a: a["not_approved_fields"].pop(),
    lambda a: a.update(snapshot_digest="0" * 64),
    lambda a: a.update(profile_fingerprint="0" * 64),
    lambda a: a.update(mapping_rules_version="rules-forged"),
    lambda a: a.update(expires_at="2099-01-01T00:00:00Z"),
    lambda a: a.update(token="v1." + "0" * 64),
    lambda a: a.update(token=""),
    lambda a: a.update(token=a["token"][:-1] + ("0" if a["token"][-1] != "0" else "1")),
    lambda a: a.update(token="é" * 10),
])
def test_tampered_approvals_are_rejected(client: TestClient, mutate) -> None:
    review, artifact = complete_review(client)
    forged = copy.deepcopy(artifact)
    mutate(forged)
    response = verify(client, review["review_id"], forged)
    assert response.status_code == 403 and response.json()["detail"] == {"valid": False, "reason": "token_invalid"}


def test_approval_cannot_be_reused_for_another_discovery(client: TestClient, service: MappingReviewService) -> None:
    review_a, artifact_a = complete_review(client, "discovery_aaa")
    # Starting another review supersedes A; build B and present A's artifact against B.
    review_b, artifact_b = complete_review(client, "discovery_bbb")
    assert artifact_a["discovery_id"] != artifact_b["discovery_id"]
    assert verify(client, review_b["review_id"], artifact_a).status_code == 403  # URL/review mismatch
    swapped = dict(artifact_a, review_id=review_b["review_id"], discovery_id="discovery_bbb")
    assert verify(client, review_b["review_id"], swapped).json()["detail"]["reason"] == "token_invalid"
    swapped_digest = dict(artifact_b, snapshot_digest=artifact_a["snapshot_digest"], discovery_id="discovery_aaa")
    assert verify(client, review_b["review_id"], swapped_digest).status_code == 403
    # A itself was superseded by B, so even its untouched artifact no longer verifies.
    stale = verify(client, review_a["review_id"], artifact_a)
    assert stale.status_code == 409 and stale.json()["detail"]["reason"] == "invalidated"
    assert verify(client, review_b["review_id"], artifact_b).status_code == 200


def test_changed_profile_invalidates_open_and_completed_reviews(client: TestClient, profile_path: Path) -> None:
    review = start(client)
    decide(client, review, EMAIL, "approve")
    write_profile(profile_path, lambda d: d["personal_information"].update(email="changed@example.test"))
    view = get_json(client, review)
    assert view["review_status"] == "invalidated" and view["invalidation_reason"] == "profile_changed"
    assert view["fields"] == [] and view["summary"] is None  # decisions and values were discarded
    assert "changed@example.test" not in str(view) and SYN_EMAIL not in str(view)
    assert decide(client, review, NAME, "approve").status_code == 409
    assert client.post(f"/reviews/{review['review_id']}/complete").status_code == 409


def test_changed_profile_invalidates_a_completed_approval(client: TestClient, profile_path: Path) -> None:
    review, artifact = complete_review(client)
    assert verify(client, review["review_id"], artifact).status_code == 200
    write_profile(profile_path, lambda d: d["location"].update(country="Elsewhere"))
    response = verify(client, review["review_id"], artifact)
    assert response.status_code == 409 and response.json()["detail"]["reason"] == "invalidated"
    assert get_json(client, review)["approval"] is None
    page = client.post(f"/reviews/{review['review_id']}/verify", content=b"",
                       headers={"content-type": "application/x-www-form-urlencoded"})
    assert page.status_code in {404, 409}


def test_profile_removed_or_corrupted_invalidates(client: TestClient, profile_path: Path) -> None:
    review, artifact = complete_review(client)
    profile_path.write_text("profile_version: 99\n", encoding="utf-8")
    assert verify(client, review["review_id"], artifact).json()["detail"]["reason"] == "invalidated"
    assert get_json(client, review)["invalidation_reason"] == "profile_unavailable"


def test_changed_mapping_rules_invalidate(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    review, artifact = complete_review(client)
    before = digest.mapping_rules_version()
    monkeypatch.setattr(aliases, "TARGETS", aliases.TARGETS[:-1])
    assert digest.mapping_rules_version() != before
    assert verify(client, review["review_id"], artifact).status_code == 409
    assert get_json(client, review)["invalidation_reason"] == "mapping_rules_changed"


def test_changed_mapping_result_invalidates(profile_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = MappingReviewService(profile_path)
    review = svc.start(make_report())
    svc.decide(review.review_id, fid("discovery_rev1", EMAIL), DecisionRequest(action="approve"))

    def drifting(report, profile):
        mapping = real_map_fields(report, profile)
        results = [r.model_copy(update={"proposed_value": "drift@example.test"}) if r.proposed_value == SYN_EMAIL else r
                   for r in mapping.results]
        return mapping.model_copy(update={"results": results})

    monkeypatch.setattr("app.mapping_review.service.map_fields", drifting)
    with pytest.raises(ReviewInvalidatedError) as caught:
        svc.decide(review.review_id, fid("discovery_rev1", NAME), DecisionRequest(action="approve"))
    assert caught.value.reason == "mapping_changed" and "drift@example.test" not in str(caught.value)


def test_corrected_value_change_is_detected_by_the_signature(client: TestClient) -> None:
    review = start(client)
    decide(client, review, PHONE, "correct", "+1 555 0199")
    for seq in (EMAIL, NAME, RESUME, COUNTRY):
        decide(client, review, seq, "approve")
    artifact = client.post(f"/reviews/{review['review_id']}/complete").json()
    entry = next(f for f in artifact["approved_fields"] if f["decision"] == "user_corrected")
    assert entry["value_source"] == "user_provided_for_this_application" and entry["approved_value"] == "+1 555 0199"
    forged = copy.deepcopy(artifact)
    next(f for f in forged["approved_fields"] if f["decision"] == "user_corrected")["approved_value"] = "+1 555 0000"
    assert verify(client, review["review_id"], forged).status_code == 403


def test_restart_invalidates_outstanding_approvals(client: TestClient, profile_path: Path) -> None:
    review, artifact = complete_review(client)
    restarted = MappingReviewService(profile_path)  # a new process: new random key, empty memory
    with pytest.raises(ApprovalVerificationError) as caught:
        restarted.verify(ApprovalArtifact.model_validate(artifact))
    assert caught.value.reason == "token_invalid"
    # Even with the same key, a restarted service has no such review.
    key_service = MappingReviewService(profile_path, signing_key=b"k" * 32)
    other = key_service.start(make_report())
    for seq in MATCHED:
        key_service.decide(other.review_id, fid("discovery_rev1", seq), DecisionRequest(action="approve"))
    issued = key_service.complete(other.review_id)
    with pytest.raises(ApprovalVerificationError) as caught:
        MappingReviewService(profile_path, signing_key=b"k" * 32).verify(issued)
    assert caught.value.reason == "unknown_review"


def test_new_review_supersedes_the_previous_one(client: TestClient) -> None:
    first = start(client, "discovery_one")
    second = start(client, "discovery_two")
    view = get_json(client, first)
    assert view["review_status"] == "invalidated" and view["invalidation_reason"] == "superseded"
    assert get_json(client, second)["review_status"] == "pending"
    assert decide(client, first, EMAIL, "approve").status_code == 409


# --------------------------------------------------------------------------
# 20: expiry and cleanup
# --------------------------------------------------------------------------


def test_expired_reviews_are_rejected_wiped_and_purged(client: TestClient, service: MappingReviewService,
                                                       clock: Clock) -> None:
    review, artifact = complete_review(client)
    clock.advance(minutes=59)
    assert verify(client, review["review_id"], artifact).status_code == 200
    clock.advance(minutes=2)
    view = get_json(client, review)
    assert view["review_status"] == "expired" and view["fields"] == [] and view["approval"] is None
    assert decide(client, review, EMAIL, "reopen").status_code == 410
    assert client.post(f"/reviews/{review['review_id']}/complete").status_code == 410
    assert verify(client, review["review_id"], artifact).json()["detail"]["reason"] == "expired"
    session = service._sessions[review["review_id"]]  # noqa: SLF001
    assert session.report is None and session.mapping is None and not session.decisions and session.artifact is None
    clock.advance(hours=2)
    assert client.get(f"/reviews/{review['review_id']}").status_code == 404
    assert review["review_id"] not in service._sessions  # noqa: SLF001


def test_expired_session_rejects_service_calls(service: MappingReviewService, clock: Clock) -> None:
    review = service.start(make_report())
    clock.advance(hours=3)
    with pytest.raises(ReviewExpiredError):
        service.decide(review.review_id, fid("discovery_rev1", EMAIL), DecisionRequest(action="approve"))
    with pytest.raises(ReviewNotFoundError):
        service.view("review_missing")


def test_tombstones_are_bounded(service: MappingReviewService) -> None:
    for i in range(40):
        service.start(make_report(f"discovery_n{i}"))
    assert len(service._sessions) <= 21  # noqa: SLF001  (20 tombstones + 1 live)


# --------------------------------------------------------------------------
# HTTP and HTML details
# --------------------------------------------------------------------------


def test_form_flow_through_the_html_screen(client: TestClient) -> None:
    page = client.get("/reviews/new")
    assert page.status_code == 200 and "discovery_json" in page.text
    started = client.post("/reviews", content=urlencode({"discovery_json": make_report().model_dump_json()}),
                          headers={"content-type": "application/x-www-form-urlencoded"}, follow_redirects=False)
    assert started.status_code == 303
    review_url = started.headers["location"]
    review_id = review_url.rsplit("/", 1)[1]
    form = {"content-type": "application/x-www-form-urlencoded"}
    decision_url = f"{review_url}/fields/{fid('discovery_rev1', EMAIL)}/decision"
    done = client.post(decision_url, content=urlencode({"action": "approve"}), headers=form, follow_redirects=False)
    assert done.status_code == 303
    # An illegal browser action re-renders the screen with the reason, not a bare error.
    blocked = client.post(f"{review_url}/fields/{fid('discovery_rev1', PASSWORD)}/decision",
                          content=urlencode({"action": "approve"}), headers=form, follow_redirects=False)
    assert blocked.status_code == 409 and "cannot be approved" in blocked.text and "Restricted fields" in blocked.text
    bad_value = client.post(f"{review_url}/fields/{fid('discovery_rev1', EMAIL + 1)}/decision",
                            content=urlencode({"action": "correct", "value": "  "}), headers=form,
                            follow_redirects=False)
    assert bad_value.status_code == 422 and "non-blank" in bad_value.text
    incomplete = client.post(f"{review_url}/complete", content=b"", headers=form, follow_redirects=False)
    assert incomplete.status_code == 409 and "still need a decision" in incomplete.text
    assert client.get(review_url, headers={"accept": "text/html"}).text.count("Reopen") == 1
    assert review_id in client.get(review_url, headers={"accept": "text/html"}).text


def test_bad_start_requests(client: TestClient, tmp_path: Path, service: MappingReviewService,
                            monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.post("/reviews", content="{not json").status_code == 422
    assert client.post("/reviews", json={"discovery_id": "x"}).status_code == 422
    bad_form = client.post("/reviews", content=urlencode({"discovery_json": "nope"}),
                           headers={"content-type": "application/x-www-form-urlencoded"})
    assert bad_form.status_code == 422 and "not a valid discovery report" in bad_form.text
    for report in (make_report("not-a-discovery-id"),):
        assert client.post("/reviews", content=report.model_dump_json()).status_code == 422
    duplicate = make_report()
    duplicate.fields[1] = duplicate.fields[1].model_copy(update={"field_id": duplicate.fields[0].field_id})
    assert client.post("/reviews", content=duplicate.model_dump_json()).status_code == 422
    with pytest.raises(ReviewStartError):
        service.start(duplicate)
    (tmp_path / "profile.yaml").unlink()
    missing = client.post("/reviews", content=make_report().model_dump_json())
    assert missing.status_code == 404
    (tmp_path / "profile.yaml").write_text(f"profile_version: 1\nsecret: {SYN_PASSWORD_HINT}\n", encoding="utf-8")
    invalid = client.post("/reviews", content=make_report().model_dump_json())
    assert invalid.status_code == 409 and SYN_PASSWORD_HINT not in invalid.text


def test_cross_origin_posts_are_refused(client: TestClient) -> None:
    review = start(client)
    url = f"/reviews/{review['review_id']}/fields/{fid('discovery_rev1', EMAIL)}/decision"
    evil = client.post(url, json={"action": "approve"}, headers={"origin": "https://evil.example"})
    assert evil.status_code == 403
    assert by_seq(get_json(client, review), EMAIL)["review_status"] == "pending"
    same = client.post(url, json={"action": "approve"}, headers={"origin": "http://testserver"})
    assert same.status_code == 200


def test_static_stylesheet_is_served(client: TestClient) -> None:
    assert client.get("/static/review.css").status_code == 200


# --------------------------------------------------------------------------
# 25-26: transience, no persistence, no browser
# --------------------------------------------------------------------------


def test_no_files_sqlite_or_logs_are_written(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                             caplog: pytest.LogCaptureFixture) -> None:
    workdir = tmp_path / "empty_cwd"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    db = Path(__file__).resolve().parent.parent / "data" / "jobcopilot.sqlite3"
    db_before = (db.stat().st_mtime_ns, db.stat().st_size) if db.exists() else None
    with caplog.at_level(logging.DEBUG):
        review, artifact = complete_review(client)
        verify(client, review["review_id"], artifact)
        client.get(f"/reviews/{review['review_id']}", headers={"accept": "text/html"})
    assert list(workdir.iterdir()) == []
    if db_before is None:
        assert not db.exists()
    else:
        assert (db.stat().st_mtime_ns, db.stat().st_size) == db_before
    for record in caplog.records:
        assert SYN_EMAIL not in record.getMessage() and SYN_NAME not in record.getMessage()


def test_service_holds_state_only_in_memory(service: MappingReviewService, tmp_path: Path) -> None:
    before = sorted(p.name for p in tmp_path.iterdir())
    service.start(make_report())
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert not any(isinstance(v, (str, bytes)) and SYN_EMAIL in str(v) for v in vars(service).values()
                   if not isinstance(v, dict))


def test_package_has_no_browser_sqlite_logging_network_or_write_calls() -> None:
    forbidden_modules = {"playwright", "sqlite3", "logging", "socket", "httpx", "requests", "urllib.request",
                         "shutil", "tempfile", "app.browser", "app.job_intelligence", "app.form_discovery.service",
                         "app.form_discovery.dom_scan", "app.form_discovery.builder"}
    # Unambiguous file-write and browser-interaction names (generic names such as replace/update
    # are excluded because datetime.replace and dict.update are harmless).
    forbidden_calls = {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "remove", "fill", "click",
                       "goto", "press", "set_input_files", "inspect_page", "dump", "safe_dump"}
    package = Path(__file__).resolve().parent.parent / "app" / "mapping_review"
    for source in package.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
            for name in names:
                assert not any(name == m or name.startswith(m + ".") for m in forbidden_modules), (source.name, name)
            if isinstance(node, ast.Call):
                func = node.func
                called = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
                assert called not in forbidden_calls, (source.name, called)


def test_mapping_endpoint_behaviour_is_unchanged(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    """Milestone 6's endpoint still maps statelessly; the review layer does not touch it."""
    from app.field_mapping import FieldMappingService
    monkeypatch.setattr(main_module, "field_mapping_service", FieldMappingService(tmp_path / "profile.yaml"))
    response = client.post("/field-mappings", content=make_report().model_dump_json(),
                           headers={"content-type": "application/json"})
    assert response.status_code == 200 and response.json()["summary"]["matched"] == 5
    assert "approval" not in response.text and "review_id" not in response.text
    assert os.path.exists(tmp_path / "profile.yaml")
