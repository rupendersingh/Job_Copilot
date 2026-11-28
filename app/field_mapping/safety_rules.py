"""Deterministic restricted-field registry.

A field matched here is never mapped, whatever its control type, alias, or
profile content. The registry is deliberately broad: a false positive costs the
user one manual answer; a false negative could place protected data in a form.
Pure; no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.field_mapping.models import RestrictedCategory
from app.field_mapping.normalizer import normalize_label

# Profile paths that may never be the source of a proposed value, even though the
# profile stores them. Supplying a fact does not authorize mapping it.
FORBIDDEN_SOURCE_PATHS: frozenset[str] = frozenset(
    {
        "application_preferences.work_authorization",
        "application_preferences.requires_sponsorship",
    }
)


@dataclass(frozen=True)
class RestrictedMatch:
    category: RestrictedCategory
    description: str
    matched_in: str  # "label", "name", "id", or "option"


@dataclass(frozen=True)
class _Rule:
    category: RestrictedCategory
    description: str
    pattern: re.Pattern[str]
    scan_options: bool = False


def _p(expression: str) -> re.Pattern[str]:
    # Patterns run against normalized text (lowercase, words separated by single spaces).
    return re.compile(expression)


# Order is priority: the first matching rule names the category.
_RULES: tuple[_Rule, ...] = (
    _Rule("credential", "credentials or authentication",
          _p(r"\b(pass ?word|passcode|passphrase|user ?name|log ?in|sign ?in|otp|one time (code|password|passcode)|"
             r"verification code|security code|authentication code|2fa|two factor)\b")),
    _Rule("work_authorization", "work authorization",
          _p(r"authori[sz]\w*\b.*\bwork|\bwork\b.*\bauthori[sz]|work permit|right to work|legally .*\bwork|"
             r"eligib\w* to work|employment eligibility|work eligibility|legal right")),
    _Rule("sponsorship", "visa or sponsorship requirements", _p(r"\bsponsor\w*")),
    _Rule("citizenship_immigration", "citizenship or immigration status",
          _p(r"\b(citizen\w*|immigration|nationality|visa|green card|permanent resident|residency status|national origin)\b")),
    _Rule("race_ethnicity", "race or ethnicity",
          _p(r"\b(race|racial|ethnic\w*|hispanic|latino|latina|latinx|african american|asian|native hawaiian|"
             r"pacific islander|american indian|alaska native)\b"), scan_options=True),
    _Rule("gender", "gender or sexual orientation",
          _p(r"\b(gender|sex|male|female|non ?binary|man|woman|transgender|sexual orientation|pronouns?|lgbt\w*)\b"),
          scan_options=True),
    _Rule("disability", "disability",
          _p(r"\b(disab\w*|handicap\w*|chronic condition)\b"), scan_options=True),
    _Rule("veteran", "veteran or military status",
          _p(r"\b(veteran\w*|military)\b"), scan_options=True),
    _Rule("other_protected", "other protected or equal-employment information",
          _p(r"\b(equal employment|eeo\w*|voluntary self identification|self identif\w*|religio\w*|marital|"
             r"date of birth|birth ?date|birthday|age|criminal|conviction\w*|pregnan\w*)\b")),
)


# User decision 2026-11-22: the restricted QUESTION categories (work authorization,
# sponsorship, citizenship, demographics, disability, veteran, EEO and other
# protected information) are switched off until the user rewrites the list and
# reactivates it. Such questions then go through the normal mapping rules
# (aliases, verified reusable answers, else manual). The credential rule is never
# switched off: passwords, OTPs and sign-in fields stay restricted (BLAST.md
# invariants 8 and 9). Read at call time, so a change takes effect immediately and
# is part of the review digest (``app.mapping_review.digest``).
RESTRICTED_QUESTIONS_ENABLED: bool = False

_ALWAYS_ON: frozenset[str] = frozenset({"credential"})


def active_rules() -> tuple[_Rule, ...]:
    """The rules in force: all of them when the question list is enabled, else credentials only."""
    if RESTRICTED_QUESTIONS_ENABLED:
        return _RULES
    return tuple(rule for rule in _RULES if rule.category in _ALWAYS_ON)


def classify_restricted(
    *,
    label: str | None,
    name: str | None = None,
    element_id: str | None = None,
    option_labels: Iterable[str] = (),
) -> RestrictedMatch | None:
    """Return the restricted category for a field, or ``None`` if nothing matches.

    The label, HTML name, and id are checked against every rule. Option labels
    are checked only against demographic categories (race, gender, disability,
    veteran), because their labels are often generic ("Please select").
    """
    sources = (("label", normalize_label(label)), ("name", normalize_label(name)), ("id", normalize_label(element_id)))
    options = [normalize_label(option) for option in option_labels]
    for rule in active_rules():
        for where, text in sources:
            if text and rule.pattern.search(text):
                return RestrictedMatch(rule.category, rule.description, where)
        if rule.scan_options and any(rule.pattern.search(option) for option in options if option):
            return RestrictedMatch(rule.category, rule.description, "option")
    return None
