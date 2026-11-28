"""Typed contracts for transient, deterministic field mapping.

A ``MappingReport`` is a set of *proposals*. It is never approval, is built in
memory for one request, and is never persisted.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.form_discovery.models import ControlType, RequiredState

MappingStatus = Literal["matched", "manual_required", "unmapped", "restricted", "unsupported", "informational"]
Confidence = Literal["high", "medium", "none"]
MatchBasis = Literal["canonical_label", "approved_alias", "reusable_answer", "none"]
SafetyClassification = Literal["standard", "restricted", "informational"]
RestrictedCategory = Literal[
    "credential",
    "citizenship_immigration",
    "work_authorization",
    "sponsorship",
    "race_ethnicity",
    "gender",
    "disability",
    "veteran",
    "other_protected",
]
ValueKind = Literal["text", "option_label", "artifact_reference"]
ReportStatus = Literal["complete", "partial", "blocked"]
MappingIssueCode = Literal[
    "restricted_field",
    "credential_field",
    "unsupported_control",
    "missing_label",
    "discovery_ambiguous",
    "duplicate_label",
    "no_profile_field",
    "missing_value",
    "ambiguous_source",
    "incompatible_control",
    "option_mismatch",
    "unverified_answer",
    "no_matching_rule",
    "artifact_reference_only",
    "discovery_not_usable",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MappingIssue(_Strict):
    code: MappingIssueCode
    message: str


class FieldMappingResult(_Strict):
    """The mapping decision for exactly one discovered field."""

    discovery_id: str
    field_id: str
    field_label: str | None
    control_type: ControlType
    required_status: RequiredState
    mapping_status: MappingStatus
    candidate_source_path: str | None = None
    proposed_value: str | None = None
    value_kind: ValueKind | None = None
    confidence: Confidence = "none"
    match_basis: MatchBasis = "none"
    normalized_label: str = ""
    target_id: str | None = None
    explanation: str
    safety_classification: SafetyClassification = "standard"
    restricted_category: RestrictedCategory | None = None
    manual_required: bool
    issues: list[MappingIssue] = Field(default_factory=list)

    @model_validator(mode="after")
    def enforce_invariants(self) -> "FieldMappingResult":
        matched = self.mapping_status == "matched"
        if matched:
            if not (self.proposed_value and self.proposed_value.strip()):
                raise ValueError("a matched result needs a non-blank proposed_value")
            if not self.candidate_source_path:
                raise ValueError("a matched result needs a candidate_source_path")
            if self.confidence == "none" or self.match_basis == "none":
                raise ValueError("a matched result needs confidence and match_basis")
            if self.manual_required:
                raise ValueError("a matched result cannot be manual_required")
            if self.safety_classification != "standard":
                raise ValueError("only a standard-safety field can be matched")
        else:
            if self.proposed_value is not None or self.value_kind is not None:
                raise ValueError("only a matched result can carry a proposed value")
            if self.confidence != "none":
                raise ValueError("an unmatched result must have confidence 'none'")
            if self.mapping_status == "informational":
                if self.manual_required:
                    raise ValueError("an informational result is not manual_required")
            elif not self.manual_required:
                raise ValueError("an unmatched answerable result must be manual_required")
        if (self.mapping_status == "restricted") != (self.safety_classification == "restricted"):
            raise ValueError("restricted status and restricted safety classification must agree")
        if self.mapping_status == "restricted" and self.restricted_category is None:
            raise ValueError("a restricted result needs a restricted_category")
        return self


class MappingSummary(_Strict):
    matched: int = 0
    manual_required: int = 0
    unmapped: int = 0
    restricted: int = 0
    unsupported: int = 0
    informational: int = 0
    # Required fields (Milestone 5 state "required") that are not matched.
    required_unresolved: int = 0


class MappingReport(_Strict):
    """Transient result of one mapping operation. Never persisted."""

    mapping_id: str
    discovery_id: str
    mapped_at: datetime
    mapping_status: ReportStatus
    profile_version: int
    results: list[FieldMappingResult] = Field(default_factory=list)
    issues: list[MappingIssue] = Field(default_factory=list)
    summary: MappingSummary = Field(default_factory=MappingSummary)
