from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.candidate_profile.models import CandidateProfile
from app.candidate_profile.service import ProfileLoadError, ProfileService, ProfileValidationError


VALID_PROFILE = """\
profile_version: 1
personal_information:
  full_name: Example Candidate
  email: example.candidate@example.test
  phone: '+1 555 0100'
location:
  city: Example City
  region: Example Region
  country: Example Country
professional_summary: A user-verified professional summary.
employment_history:
  - employer: Example Employer
    title: Example Role
    start_date: 2020-01-01
    end_date: 2021-01-01
education: []
skills:
  - name: Python
    level: advanced
certifications: []
online_profiles:
  - label: Portfolio
    url: https://example.test/portfolio
resume_references:
  - label: Primary resume
    path: resumes/resume.pdf
reusable_answers:
  - question: Why this role?
    answer: User-provided answer.
    provenance: user_supplied
    verification_status: verified
application_preferences:
  desired_locations: [Example City]
  employment_types: [full_time]
"""


def write_profile(tmp_path: Path, content: str = VALID_PROFILE) -> Path:
    path = tmp_path / "profile.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_loads_valid_candidate_profile(tmp_path: Path) -> None:
    profile = ProfileService().load(write_profile(tmp_path))

    assert profile.personal_information.full_name == "Example Candidate"
    assert profile.employment_history[0].start_date.isoformat() == "2020-01-01"


def test_loads_profile_with_missing_optional_candidate_information(tmp_path: Path) -> None:
    path = write_profile(tmp_path)
    profile = ProfileService().update(
        path,
        {"personal_information": {"email": None, "phone": None}, "professional_summary": None},
    )

    assert profile.personal_information.email is None
    assert profile.professional_summary is None


def test_reports_missing_mandatory_profile_structure(tmp_path: Path) -> None:
    path = write_profile(tmp_path, "personal_information: {}\n")

    with pytest.raises(ProfileValidationError, match="profile_version"):
        ProfileService().load(path)


def test_rejects_invalid_field_types_and_unknown_secret_fields() -> None:
    with pytest.raises(ValidationError):
        CandidateProfile.model_validate({"profile_version": 1, "personal_information": [], "location": {}, "professional_summary": None, "employment_history": [], "education": [], "skills": [], "certifications": [], "online_profiles": [], "resume_references": [], "reusable_answers": [], "application_preferences": {}})
    with pytest.raises(ValidationError, match="password"):
        CandidateProfile.model_validate({"profile_version": 1, "personal_information": {}, "location": {}, "professional_summary": None, "employment_history": [], "education": [], "skills": [], "certifications": [], "online_profiles": [], "resume_references": [], "reusable_answers": [], "application_preferences": {"password": "not allowed"}})


def test_reports_malformed_yaml_and_invalid_dates(tmp_path: Path) -> None:
    malformed = write_profile(tmp_path, "profile_version: [\n")
    with pytest.raises(ProfileLoadError, match="malformed"):
        ProfileService().load(malformed)

    invalid_date = write_profile(tmp_path, VALID_PROFILE.replace("2020-01-01", "not-a-date", 1))
    with pytest.raises(ProfileValidationError, match="start_date"):
        ProfileService().load(invalid_date)


def test_save_reload_and_update_preserve_existing_candidate_information(tmp_path: Path) -> None:
    service = ProfileService()
    path = write_profile(tmp_path)
    original = service.load(path)
    service.save(path, original)
    reloaded = service.load(path)
    updated = service.update(path, {"personal_information": {"phone": "+1 555 0101"}})

    assert reloaded == original
    assert updated.personal_information.full_name == "Example Candidate"
    assert updated.personal_information.phone == "+1 555 0101"
    assert updated.employment_history == original.employment_history


def test_ai_generated_answers_cannot_be_marked_verified() -> None:
    with pytest.raises(ValidationError, match="AI-generated"):
        CandidateProfile.model_validate({"profile_version": 1, "personal_information": {}, "location": {}, "professional_summary": None, "employment_history": [], "education": [], "skills": [], "certifications": [], "online_profiles": [], "resume_references": [], "reusable_answers": [{"question": "Question", "answer": "Draft", "provenance": "ai_generated", "verification_status": "verified"}], "application_preferences": {}})


def test_private_profile_paths_are_ignored_by_gitignore() -> None:
    ignored = (Path(__file__).parents[1] / ".gitignore").read_text(encoding="utf-8")

    assert "candidate_data/profile.yaml" in ignored
    assert "candidate_data/resumes/" in ignored
