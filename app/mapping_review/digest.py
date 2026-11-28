"""Deterministic canonical forms and SHA-256 digests for review snapshots.

Pure functions, no I/O. A digest is only as meaningful as what goes into it, so
the inputs are listed explicitly here and documented in
``architecture/review-and-approval.md``.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from typing import Any

from app.candidate_profile.models import CandidateProfile
from app.field_mapping import aliases, safety_rules
from app.field_mapping.models import FieldMappingResult
from app.form_discovery.models import DiscoveredField

# Bump when review eligibility or correction rules in this package change.
REVIEW_RULES_REVISION = "review-1"
SNAPSHOT_FORMAT = 1


def canonical_json(value: Any) -> bytes:
    """Stable bytes for any JSON-compatible value (sorted keys, no whitespace, ASCII)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _jsonable(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {field.name: _jsonable(getattr(value, field.name)) for field in dataclasses.fields(value)}
    if isinstance(value, (frozenset, set)):
        return sorted(_jsonable(item) for item in value)
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, re.Pattern):
        return value.pattern
    return value


def profile_fingerprint(profile: CandidateProfile) -> str:
    """Digest of every profile fact, so any profile change changes the fingerprint.

    The fingerprint is a one-way hash; it does not expose profile content.
    """
    return sha256_hex(profile.model_dump(mode="json"))


def mapping_rules_version() -> str:
    """Digest of the mapping and safety rules in force (alias registry, schema-gap
    labels, restricted-field rules, forbidden sources) plus this package's own
    revision. Computed on demand so a rule change is always noticed."""
    material = {
        "targets": _jsonable(aliases.TARGETS),
        "schema_gap_labels": _jsonable(aliases.SCHEMA_GAP_LABELS),
        "restricted_rules": _jsonable(safety_rules._RULES),  # noqa: SLF001 - read-only fingerprint input
        "restricted_questions_enabled": safety_rules.RESTRICTED_QUESTIONS_ENABLED,
        "forbidden_source_paths": _jsonable(safety_rules.FORBIDDEN_SOURCE_PATHS),
        "review": REVIEW_RULES_REVISION,
    }
    return f"rules-{sha256_hex(material)[:24]}"


def result_digest(result: FieldMappingResult) -> str:
    """Digest of one complete mapping result (status, value, source, confidence,
    safety classification, explanation, issues)."""
    return sha256_hex(result.model_dump(mode="json"))


def field_digest(field: DiscoveredField) -> str:
    """Digest of one discovered field's identity and classification."""
    return sha256_hex(field.model_dump(mode="json"))


def snapshot_digest(
    *,
    discovery_id: str,
    profile_fp: str,
    rules_version: str,
    fields: list[DiscoveredField],
    results: list[FieldMappingResult],
) -> str:
    """Digest of the exact reviewed state. Order-independent: entries are keyed by
    field id, so reordering results does not change the digest but changing any
    one of them, the discovery id, the profile, or the rules does."""
    by_id = {result.field_id: result for result in results}
    entries = {field.field_id: [field_digest(field), result_digest(by_id[field.field_id])] for field in fields}
    return sha256_hex(
        {
            "format": SNAPSHOT_FORMAT,
            "discovery_id": discovery_id,
            "profile_fingerprint": profile_fp,
            "mapping_rules_version": rules_version,
            "fields": entries,
        }
    )
