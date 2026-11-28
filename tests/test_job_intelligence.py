from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main_module
from app.job_intelligence.parser import JobParser
from app.job_intelligence.repository import JobRepository


VALID_JOB_HTML = """
<html><body><main>
  <h1>Senior Backend Engineer</h1>
  <div class="company-name">Example Labs</div>
  <div class="location">Bengaluru, India</div>
  <div class="employment-type">Full-time</div>
  <h2>Responsibilities</h2><ul><li>Build reliable APIs</li><li>Review production changes</li></ul>
  <h2>Skills</h2><ul><li>Python</li><li>SQL</li></ul>
  <h2>Requirements</h2><ul><li>5+ years of backend experience</li><li>Clear written communication</li></ul>
</main></body></html>
"""


def test_parser_extracts_all_approved_job_fields() -> None:
    record = JobParser().extract("https://jobs.example.test/backend", VALID_JOB_HTML)

    assert record.extraction_status == "complete"
    assert record.company == "Example Labs"
    assert record.title == "Senior Backend Engineer"
    assert record.location == "Bengaluru, India"
    assert record.employment_type == "Full-time"
    assert record.experience_requirements == ["5+ years of backend experience"]
    assert record.required_skills == ["Python", "SQL"]
    assert record.responsibilities == ["Build reliable APIs", "Review production changes"]
    assert record.extraction_issues == []


def test_parser_reports_missing_job_fields_without_guessing() -> None:
    record = JobParser().extract("https://jobs.example.test/backend", "<html><body><h1>Engineer</h1></body></html>")

    assert record.extraction_status == "partial"
    assert record.title == "Engineer"
    assert record.company is None
    assert {issue.field for issue in record.extraction_issues} == {
        "company", "location", "experience_requirements", "required_skills", "responsibilities", "employment_type"
    }


def test_parser_reports_ambiguous_scalar_job_fields() -> None:
    record = JobParser().extract(
        "https://jobs.example.test/backend",
        "<html><body><h1>Engineer</h1><div class='company-name'>First Co</div><div class='company-name'>Second Co</div></body></html>",
    )

    company_issue = next(issue for issue in record.extraction_issues if issue.field == "company")
    assert record.company is None
    assert company_issue.reason == "ambiguous"


def test_parser_marks_malformed_or_unusable_content_failed() -> None:
    record = JobParser().extract("https://jobs.example.test/backend", "this is not HTML")

    assert record.extraction_status == "failed"
    assert {issue.reason for issue in record.extraction_issues} == {"malformed_content"}


def test_repository_round_trips_structured_job_record(tmp_path: Path) -> None:
    repository = JobRepository(tmp_path / "jobs.sqlite3")
    saved = repository.save(JobParser().extract("https://jobs.example.test/backend", VALID_JOB_HTML))

    restored = repository.get(saved.job_id)

    assert restored == saved


def test_jobs_api_validates_loads_and_retrieves_locally(monkeypatch, tmp_path: Path) -> None:
    class FakeReader:
        def read(self, source_url: str) -> str:
            assert source_url == "https://jobs.example.test/backend"
            return VALID_JOB_HTML

    monkeypatch.setattr(main_module, "job_page_reader", FakeReader())
    monkeypatch.setattr(main_module, "job_repository", JobRepository(tmp_path / "jobs.sqlite3"))
    client = TestClient(main_module.app)

    created = client.post("/jobs", json={"source_url": "https://jobs.example.test/backend"})
    restored = client.get(f"/jobs/{created.json()['job_id']}")
    invalid = client.post("/jobs", json={"source_url": "not-a-url"})

    assert created.status_code == 201
    assert created.json()["extraction_status"] == "complete"
    assert restored.status_code == 200
    assert restored.json()["title"] == "Senior Backend Engineer"
    assert invalid.status_code == 422
