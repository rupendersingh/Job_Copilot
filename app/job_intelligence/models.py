"""Typed data contracts for the Milestone 3 job-intelligence boundary."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class JobLoadRequest(BaseModel):
    """A single user-supplied public job-page URL."""

    source_url: str = Field(min_length=1, max_length=2_048)

    @field_validator("source_url")
    @classmethod
    def require_http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("source_url must be an absolute HTTP(S) URL.")
        return value


class ExtractionIssue(BaseModel):
    """An explicit reason an approved field was not safely extracted."""

    field: Literal[
        "company",
        "title",
        "location",
        "experience_requirements",
        "required_skills",
        "responsibilities",
        "employment_type",
    ]
    reason: Literal["not_found", "ambiguous", "malformed_content"]


class JobRecord(BaseModel):
    """Normalized facts from one job page, separate from candidate data."""

    job_id: str = Field(default_factory=lambda: f"job_{uuid4()}")
    source_url: str
    ats: str | None = None
    company: str | None = None
    title: str | None = None
    location: str | None = None
    description_text: str | None = None
    requirements: list[str] = Field(default_factory=list)
    experience_requirements: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    employment_type: str | None = None
    extracted_at: datetime
    extraction_status: Literal["complete", "partial", "failed"]
    extraction_issues: list[ExtractionIssue] = Field(default_factory=list)
