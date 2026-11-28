"""Controlled alias registry: the only way a label can reach a profile path.

Matching is exact equality of normalized labels. There is no substring,
semantic, or edit-distance matching. The registry validates itself at import.
Pure; no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.field_mapping.normalizer import normalize_label
from app.field_mapping.safety_rules import FORBIDDEN_SOURCE_PATHS, classify_restricted

TargetKind = Literal["scalar", "online_profile", "resume"]
MatchKind = Literal["canonical_label", "approved_alias"]


@dataclass(frozen=True)
class MappingTarget:
    target_id: str
    kind: TargetKind
    source_path: str  # real CandidateProfile path (for online_profile, the list name)
    description: str
    canonical: frozenset[str]
    aliases: frozenset[str]
    controls: frozenset[str]
    choice_ok: bool = False  # select / radio_group allowed when one option matches exactly
    profile_labels: frozenset[str] = frozenset()  # online_profile: accepted entry labels


def _norm(*labels: str) -> frozenset[str]:
    return frozenset(normalize_label(label) for label in labels)


TARGETS: tuple[MappingTarget, ...] = (
    MappingTarget("full_name", "scalar", "personal_information.full_name", "full name",
                  _norm("Full Name"), _norm("Name", "Your Name"), frozenset({"text"})),
    MappingTarget("first_name", "scalar", "personal_information.first_name", "first name",
                  _norm("First Name"), _norm("Given Name", "Given Name(s)", "Legal First Name"), frozenset({"text"})),
    MappingTarget("last_name", "scalar", "personal_information.last_name", "last name",
                  _norm("Last Name"), _norm("Family Name", "Surname", "Legal Last Name"), frozenset({"text"})),
    MappingTarget("email", "scalar", "personal_information.email", "email address",
                  _norm("Email"), _norm("Email Address", "E-mail", "E-mail Address"), frozenset({"email", "text"})),
    MappingTarget("phone", "scalar", "personal_information.phone", "phone number",
                  _norm("Phone"), _norm("Phone Number", "Telephone", "Telephone Number", "Mobile", "Mobile Number"),
                  frozenset({"tel", "text"})),
    MappingTarget("city", "scalar", "location.city", "city",
                  _norm("City"), _norm("Current City", "City of Residence"), frozenset({"text"})),
    MappingTarget("address_line1", "scalar", "location.address_line1", "address line 1",
                  _norm("Address Line 1"), frozenset(), frozenset({"text"})),
    MappingTarget("address_line2", "scalar", "location.address_line2", "address line 2",
                  _norm("Address Line 2"), frozenset(), frozenset({"text"})),
    MappingTarget("address_line3", "scalar", "location.address_line3", "address line 3",
                  _norm("Address Line 3"), frozenset(), frozenset({"text"})),
    MappingTarget("postal_code", "scalar", "location.postal_code", "postal code",
                  _norm("Postal Code"), frozenset(), frozenset({"text"})),
    MappingTarget("region", "scalar", "location.region", "state or region",
                  _norm("Region"), _norm("State", "Province", "State/Province", "State or Province"),
                  frozenset({"text"}), choice_ok=True),
    MappingTarget("country", "scalar", "location.country", "country",
                  _norm("Country"), _norm("Country of Residence", "Current Country"),
                  frozenset({"text"}), choice_ok=True),
    MappingTarget("salary_expectations", "scalar", "application_preferences.salary_expectations", "salary expectations",
                  _norm("Salary Expectations"),
                  _norm("Desired Salary", "Expected Salary", "Salary Expectation", "Salary Requirements",
                        "What are your salary expectations?"),
                  frozenset({"text", "textarea"})),
    MappingTarget("notice_period", "scalar", "application_preferences.notice_period", "notice period",
                  _norm("Notice Period"), _norm("Current Notice Period"), frozenset({"text"}), choice_ok=True),
    MappingTarget("linkedin", "online_profile", "online_profiles", "LinkedIn profile URL",
                  _norm("LinkedIn Profile"), _norm("LinkedIn", "LinkedIn URL", "LinkedIn Profile URL"),
                  frozenset({"url", "text"}), profile_labels=_norm("LinkedIn")),
    MappingTarget("github", "online_profile", "online_profiles", "GitHub profile URL",
                  _norm("GitHub Profile"), _norm("GitHub", "GitHub URL", "GitHub Profile URL"),
                  frozenset({"url", "text"}), profile_labels=_norm("GitHub")),
    MappingTarget("portfolio", "online_profile", "online_profiles", "portfolio URL",
                  _norm("Portfolio"), _norm("Portfolio Website", "Portfolio URL", "Portfolio Link"),
                  frozenset({"url", "text"}), profile_labels=_norm("Portfolio")),
    MappingTarget("website", "online_profile", "online_profiles", "website URL",
                  _norm("Website"), _norm("Personal Website", "Website URL"),
                  frozenset({"url", "text"}), profile_labels=_norm("Website", "Personal Website")),
    MappingTarget("resume", "resume", "resume_references", "resume reference",
                  _norm("Resume", "CV", "Resume/CV"), _norm("Curriculum Vitae"), frozenset({"file"})),
)

# Labels the profile schema cannot answer. Listed explicitly so the explanation is
# precise ("the schema has no such field") rather than a generic "unmapped".
SCHEMA_GAP_LABELS: dict[str, str] = {
    normalize_label(label): explanation
    for labels, explanation in (
        (("Preferred First Name", "Preferred Name"),
         "The profile has no preferred-name field; it may differ from the legal first name, so answer it manually."),
        (("Local Given Name(s)", "Local Family Name", "Phone Extension"),
         "The profile has no local-name or phone-extension field; answer it manually."),
    )
    for label in labels
}


def lookup_target(normalized_label: str) -> tuple[MappingTarget, MatchKind] | None:
    """Return the target and match kind for an exact normalized label, or ``None``."""
    for target in TARGETS:
        if normalized_label in target.canonical:
            return target, "canonical_label"
        if normalized_label in target.aliases:
            return target, "approved_alias"
    return None


def validate_registry() -> None:
    """Fail fast if the registry is unsafe or contradictory."""
    seen: dict[str, str] = {}
    for target in TARGETS:
        if target.source_path in FORBIDDEN_SOURCE_PATHS:
            raise ValueError(f"target {target.target_id} uses a forbidden source path")
        if not target.canonical or "" in target.canonical | target.aliases:
            raise ValueError(f"target {target.target_id} has an empty label")
        for label in target.canonical | target.aliases:
            if label in seen:
                raise ValueError(f"label {label!r} belongs to both {seen[label]} and {target.target_id}")
            seen[label] = target.target_id
            if classify_restricted(label=label) is not None:
                raise ValueError(f"alias {label!r} of {target.target_id} is a restricted label")
    for label in SCHEMA_GAP_LABELS:
        if label in seen:
            raise ValueError(f"schema-gap label {label!r} is also mapped to {seen[label]}")


validate_registry()
