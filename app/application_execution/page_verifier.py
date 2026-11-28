"""Live page verification: identity of the page and structural integrity of the form.

Pure Python over ``DiscoveryReport`` objects. Discovery ids and field ids are
run-specific, so they are never compared. Instead each answerable field is
reduced to a *structural signature* (control type, label, name, element id,
form index, required state, options, accept, visibility, safety status) and
compared as a canonical SHA-256. Informational fields (hidden inputs, buttons,
CAPTCHA response helpers) are volatile and excluded.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import urlparse

from app.field_mapping.safety_rules import classify_restricted
from app.form_discovery.models import DiscoveredField, DiscoveryReport
from app.mapping_review.digest import sha256_hex

_TITLE = re.compile(r"^\s*Job Application for (?P<title>.+?) at (?P<company>.+?)\s*$")


def field_signature(item: DiscoveredField) -> dict:
    """Structural identity of one field. Excludes field_id, sequence and any value."""
    return {
        "control_type": item.control_type,
        "html_type": item.html_type,
        "label": item.label,
        "label_source": item.label_source,
        "name": item.name,
        "element_id": item.element_id,
        "form_index": item.form_index,
        "required": item.required,
        "required_evidence": item.required_evidence,
        "options": [[option.label, option.is_placeholder, option.disabled] for option in item.options],
        "multiple": item.multiple,
        "accept": item.accept,
        "visible": item.visible,
        "disabled": item.disabled,
        "discovery_status": item.discovery_status,
        "sensitive": item.sensitive,
        "issues": sorted(issue.code for issue in item.issues),
    }


def signature_digest(item: DiscoveredField) -> str:
    return sha256_hex(field_signature(item))


def _answerable(report: DiscoveryReport) -> list[DiscoveredField]:
    return [item for item in report.fields if item.discovery_status != "informational"]


def page_fingerprint(report: DiscoveryReport, removed_files: list[DiscoveredField] | None = None) -> str:
    """Canonical fingerprint of a page: its location and its answerable fields, order-independent.

    ``removed_files`` are file fields of the reviewed snapshot that the portal replaced after the
    user attached a file themselves (Milestone 9 only); they are counted as if still present, so the
    fingerprint still equals the filled page's only when nothing else changed."""
    final = urlparse(report.final_url or "")
    fields = [signature_digest(item) for item in _answerable(report)]
    fields += [signature_digest(item) for item in removed_files or []]
    return sha256_hex({
        "host": (final.hostname or "").lower(),
        "path": final.path,
        "fields": sorted(fields),
    })


def job_identity(page_title: str | None) -> tuple[str | None, str | None]:
    """``(job_title, company)`` from a Greenhouse page title, or ``(None, None)`` when it does not match."""
    match = _TITLE.match(page_title or "")
    return (match["title"], match["company"]) if match else (None, None)


def identity_mismatch(approved: DiscoveryReport, live: DiscoveryReport) -> str | None:
    """Return a reason code if the live page is not the page that was reviewed, else ``None``."""
    approved_url, live_url = urlparse(approved.final_url or ""), urlparse(live.final_url or "")
    if (approved_url.hostname or "").lower() != (live_url.hostname or "").lower():
        return "host_changed"
    if approved_url.path.rstrip("/") != live_url.path.rstrip("/"):
        return "path_changed"
    if approved.page_title and _squash(approved.page_title) != _squash(live.page_title):
        return "title_changed"
    return None


def _squash(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()


def live_is_restricted(item: DiscoveredField) -> bool:
    match = classify_restricted(label=item.label, name=item.name, element_id=item.element_id,
                                option_labels=[option.label for option in item.options])
    return item.sensitive or item.discovery_status == "restricted" or match is not None


@dataclass
class StructureComparison:
    """Outcome of comparing the approved snapshot with a fresh live discovery."""

    problems: list[str] = field(default_factory=list)
    # approved field id -> the one live field with an identical signature
    pairs: dict[str, DiscoveredField] = field(default_factory=dict)
    # reviewed file fields that disappeared and are tolerated as manual uploads (Milestone 9 only)
    removed_files: list[DiscoveredField] = field(default_factory=list)
    # labels only (page structure, never values), for the user's diagnosis of a mismatch
    removed_labels: list[str] = field(default_factory=list)
    added_labels: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _manual_upload_candidate(item: DiscoveredField, untouchable: set[str]) -> bool:
    """A reviewed file field that JobCopilot did not upload to and that is not restricted or sensitive."""
    return (item.control_type == "file" and item.field_id not in untouchable
            and not item.sensitive and not live_is_restricted(item))


def compare_structure(approved: DiscoveryReport, live: DiscoveryReport, approved_ids: list[str], *,
                      tolerate_removed_files: bool = False,
                      operated_ids: set[str] | None = None) -> StructureComparison:
    """Compare the relevant structure. Any problem means the whole operation must abort.

    * every approved field must have exactly one live field with the same signature
      (otherwise ``approved_field_missing`` / ``approved_field_changed`` / ``approved_field_ambiguous``);
    * no live approved target may be restricted (``approved_field_restricted``);
    * the multiset of answerable-field signatures must be identical, so a field that
      appeared or disappeared (for example a new restricted question) is caught
      (``fields_added`` / ``fields_removed``).

    With ``tolerate_removed_files`` (final submission inspection only), a reviewed file field that
    is gone from the live page is not a problem when JobCopilot did not upload to it
    (``operated_ids``) and it is neither restricted nor sensitive: portals such as Greenhouse
    replace the file input once the user attaches a file. Such fields are returned in
    ``removed_files`` for the user's attestation. Any other removal, and every addition or
    change, still fails.
    """
    result = StructureComparison()
    untouchable = set(operated_ids or ())
    live_fields = _answerable(live)
    by_digest: dict[str, list[DiscoveredField]] = {}
    for item in live_fields:
        by_digest.setdefault(signature_digest(item), []).append(item)

    before = Counter(signature_digest(item) for item in _answerable(approved))
    after = Counter(signature_digest(item) for item in live_fields)
    missing = before - after
    tolerated_ids: set[str] = set()
    if tolerate_removed_files:
        for item in sorted(_answerable(approved), key=lambda f: f.sequence):
            digest = signature_digest(item)
            if missing[digest] > 0 and _manual_upload_candidate(item, untouchable):
                missing[digest] -= 1
                tolerated_ids.add(item.field_id)
                result.removed_files.append(item)
        missing = +missing

    approved_by_id = {item.field_id: item for item in approved.fields}
    for field_id in approved_ids:
        source = approved_by_id.get(field_id)
        if source is None:
            result.problems.append("approved_field_missing")
            continue
        if field_id in tolerated_ids:
            continue  # approved but never uploaded by JobCopilot; the user attached it themselves
        hits = by_digest.get(signature_digest(source), [])
        if len(hits) == 1:
            if live_is_restricted(hits[0]):
                result.problems.append("approved_field_restricted")
            else:
                result.pairs[field_id] = hits[0]
        elif len(hits) > 1:
            result.problems.append("approved_field_ambiguous")
        else:
            same_control = [item for item in live_fields
                            if (source.element_id and item.element_id == source.element_id)
                            or (source.name and item.name == source.name)]
            result.problems.append("approved_field_changed" if same_control else "approved_field_missing")

    added = after - before
    if added:
        result.problems.append("fields_added")
        result.added_labels = _labels(live_fields, added)
    if missing:
        result.problems.append("fields_removed")
        result.removed_labels = _labels(_answerable(approved), missing)
    result.problems = sorted(set(result.problems))
    return result


def _labels(fields: list[DiscoveredField], digests: Counter) -> list[str]:
    remaining = Counter(digests)
    out: list[str] = []
    for item in sorted(fields, key=lambda f: f.sequence):
        digest = signature_digest(item)
        if remaining[digest] > 0:
            remaining[digest] -= 1
            out.append(f"{item.label or '(no label)'} [{item.control_type}]")
    return out
