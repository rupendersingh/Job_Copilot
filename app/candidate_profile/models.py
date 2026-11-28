"""Typed, local-only candidate profile contract."""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictStr, field_validator, model_validator


NonEmptyText = Annotated[StrictStr, Field(min_length=1, max_length=4_000)]
ShortText = Annotated[StrictStr, Field(min_length=1, max_length=255)]


class ProfileModel(BaseModel):
    """Reject unknown fields so credentials cannot be silently retained."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PersonalInformation(ProfileModel):
    full_name: ShortText | None = None
    # Stored as the user wrote them; never derived from full_name (the name is never split).
    first_name: ShortText | None = None
    last_name: ShortText | None = None
    email: ShortText | None = None
    phone: ShortText | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and ("@" not in value or value.startswith("@") or value.endswith("@")):
            raise ValueError("email must contain a local part and domain")
        return value


class Location(ProfileModel):
    address_line1: ShortText | None = None
    address_line2: ShortText | None = None
    address_line3: ShortText | None = None
    postal_code: ShortText | None = None
    city: ShortText | None = None
    region: ShortText | None = None
    country: ShortText | None = None


class EmploymentEntry(ProfileModel):
    employer: ShortText
    title: ShortText
    start_date: date
    end_date: date | None = None
    description: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "EmploymentEntry":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class EducationEntry(ProfileModel):
    institution: ShortText
    qualification: ShortText
    field_of_study: ShortText | None = None
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "EducationEntry":
        if self.start_date is not None and self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class Skill(ProfileModel):
    name: ShortText
    level: Literal["beginner", "intermediate", "advanced", "expert"] | None = None


class Certification(ProfileModel):
    name: ShortText
    issuer: ShortText | None = None
    issued_date: date | None = None
    expires_date: date | None = None
    credential_url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> "Certification":
        if self.issued_date is not None and self.expires_date is not None and self.expires_date < self.issued_date:
            raise ValueError("expires_date cannot be before issued_date")
        return self


class OnlineProfile(ProfileModel):
    label: ShortText
    url: HttpUrl


class ResumeReference(ProfileModel):
    label: ShortText
    path: ShortText


class AnswerProvenance(StrEnum):
    USER_SUPPLIED = "user_supplied"
    USER_VERIFIED = "user_verified"
    AI_GENERATED = "ai_generated"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"


class ReusableAnswer(ProfileModel):
    question: NonEmptyText
    answer: NonEmptyText
    provenance: AnswerProvenance
    verification_status: VerificationStatus

    @model_validator(mode="after")
    def protect_ai_generated_answers(self) -> "ReusableAnswer":
        if self.provenance is AnswerProvenance.AI_GENERATED and self.verification_status is not VerificationStatus.UNVERIFIED:
            raise ValueError("AI-generated answers must remain unverified until explicitly approved as user_verified")
        return self


class ApplicationPreferences(ProfileModel):
    """Approved optional preferences; arbitrary secret-bearing fields are rejected."""

    work_authorization: ShortText | None = None
    requires_sponsorship: bool | None = None
    willing_to_relocate: bool | None = None
    desired_locations: list[ShortText] = Field(default_factory=list)
    employment_types: list[ShortText] = Field(default_factory=list)
    salary_expectations: ShortText | None = None
    notice_period: ShortText | None = None


class CandidateProfile(ProfileModel):
    """Versioned candidate facts supplied and maintained locally by the user."""

    profile_version: Literal[1]
    personal_information: PersonalInformation
    location: Location
    professional_summary: NonEmptyText | None = None
    employment_history: list[EmploymentEntry]
    education: list[EducationEntry]
    skills: list[Skill]
    certifications: list[Certification]
    online_profiles: list[OnlineProfile]
    resume_references: list[ResumeReference]
    reusable_answers: list[ReusableAnswer]
    application_preferences: ApplicationPreferences
