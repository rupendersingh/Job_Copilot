"""Merge explicitly supplied legacy profile facts without replacing local answers.

Only the requested missing address fields and exact reusable answers are selected.
The source document is data, never instructions; it is not modified or copied whole.
"""

from collections.abc import Mapping
import re
from typing import Any

from app.candidate_profile.models import CandidateProfile, ReusableAnswer
from app.field_mapping.normalizer import normalize_label
from app.field_mapping.safety_rules import classify_restricted


class ProfileEnrichmentError(ValueError):
    """Safe error without source values."""


def enrichment_changes(source: Mapping[str, Any], current: CandidateProfile) -> tuple[dict, dict[str, int]]:
    """Return mergeable changes and counts; existing conflicting facts win."""
    changes: dict[str, Any] = {"location": {}, "reusable_answers": []}
    counts = {"address_fields_added": 0, "answers_added": 0, "conflicts": 0,
              "credential_answers_skipped": 0, "unverified_answers_added": 0}
    identity = source.get("identity", {})
    if not isinstance(identity, Mapping) or not isinstance(identity.get("address", {}), Mapping):
        raise ProfileEnrichmentError("Source address structure is invalid.")
    address = identity.get("address", {})
    for source_key, target_key in (("line1", "address_line1"), ("line2", "address_line2"),
                                   ("line3", "address_line3"), ("postal_code", "postal_code")):
        value = address.get(source_key)
        if value is None or value == "":
            continue
        if not isinstance(value, str):
            raise ProfileEnrichmentError("Source address facts must be text; no numeric coercion is applied.")
        value = value.strip()
        if not value:
            continue
        existing = getattr(current.location, target_key)
        if existing is None:
            changes["location"][target_key] = value
            counts["address_fields_added"] += 1
        elif existing != value:
            counts["conflicts"] += 1

    answers = [answer.model_dump(mode="json") for answer in current.reusable_answers]

    def add_answer(question: str, value: str, provenance: str = "user_supplied", verified: bool = True) -> None:
        restricted = classify_restricted(label=question)
        if restricted is not None and restricted.category == "credential":
            counts["credential_answers_skipped"] += 1
            return
        answer = ReusableAnswer(question=question, answer=value, provenance=provenance,
                                verification_status="verified" if verified else "unverified")
        existing = [entry for entry in answers
                    if normalize_label(entry["question"]) == normalize_label(answer.question)]
        if existing:
            if any(entry["answer"] != answer.answer for entry in existing):
                counts["conflicts"] += 1
            return
        answers.append(answer.model_dump(mode="json"))
        counts["answers_added"] += 1
        if not verified:
            counts["unverified_answers_added"] += 1

    bank = source.get("answer_bank", [])
    if not isinstance(bank, list):
        raise ProfileEnrichmentError("Source answer bank must be a list.")
    for entry in bank:
        if not isinstance(entry, Mapping):
            raise ProfileEnrichmentError("Source answer entry is invalid.")
        question = entry.get("question")
        if not isinstance(question, str):
            raise ProfileEnrichmentError("Source question must be text.")
        restricted = classify_restricted(label=question)
        if restricted is not None and restricted.category == "credential":
            counts["credential_answers_skipped"] += 1
            continue
        value = entry.get("answer")
        if not isinstance(value, str):
            raise ProfileEnrichmentError("Source answer must be text.")
        origin = str(entry.get("source", "")).strip().casefold()
        human = origin in {"human_written", "human_picked", "user_supplied", "user_provided", "user_verified"}
        # The document is user-supplied; unknown answer authorship stays unverified.
        ai = re.search(r"\b(ai|llm|generated|draft|openai)\b", origin.replace("_", " ")) is not None
        add_answer(question, value, provenance="ai_generated" if ai else "user_supplied", verified=human and not ai)

    compensation = source.get("compensation", {})
    if not isinstance(compensation, Mapping):
        raise ProfileEnrichmentError("Source compensation structure is invalid.")
    salary, currency = compensation.get("current_salary"), compensation.get("currency")
    if salary is not None and currency is not None:
        if type(salary) not in {int, float, str} or not isinstance(currency, str) or not currency.strip():
            raise ProfileEnrichmentError("Source salary amount/currency is invalid.")
        if isinstance(salary, float) and (salary != salary or abs(salary) == float("inf")):
            raise ProfileEnrichmentError("Source salary must be finite.")
        # Keep amount and currency; never invent an annual/monthly pay period.
        add_answer("What is your current salary?", f"{salary} {currency.strip()}")

    availability = source.get("availability", {})
    if not isinstance(availability, Mapping):
        raise ProfileEnrichmentError("Source availability structure is invalid.")
    relocation = availability.get("open_to_relocation")
    if relocation is not None:
        if type(relocation) is not bool:
            raise ProfileEnrichmentError("Source relocation preference must be a boolean.")
        add_answer("Are you open to relocation?", "Yes" if relocation else "No")

    changes["reusable_answers"] = answers
    # Validate the exact resulting document before a caller can save it.
    merged = current.model_dump(mode="json")
    merged["location"].update(changes["location"])
    merged["reusable_answers"] = answers
    CandidateProfile.model_validate(merged)
    return changes, counts
