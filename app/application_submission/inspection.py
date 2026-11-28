"""Fresh, read-only inspection of the live page immediately before preview and before the click.

Runs on the browser worker thread. It never changes the page. It re-establishes, from
the live browser and not from any earlier result, that:

* the page is still the reviewed Greenhouse application (host, path, title, no gate);
* its structure still equals the reviewed snapshot and the fingerprint of the filled page, except
  that a reviewed file field JobCopilot did not upload to may have been replaced by the portal after
  the user attached a file; each such field must be attested by the user;
* every automatically filled field still holds its approved value (read-back);
* no restricted or unsupported field was part of the automatic fill;
* every required field that JobCopilot did not fill is listed as unresolved;
* exactly one native submit control exists.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from playwright.sync_api import Page

from app.application_execution import readback_verifier
from app.application_execution.approval_gate import ApprovalGateError, check_application_url, ineligibility
from app.application_execution.locator_resolver import resolve_target, selector_for
from app.application_execution.page_verifier import (
    compare_structure,
    identity_mismatch,
    job_identity,
    live_is_restricted,
    page_fingerprint,
    signature_digest,
)
from app.application_execution.service import ExecutionHandoff
from app.application_submission.submit_locator import SubmitControl, SubmitProblem, find_submit_control
from app.form_discovery.builder import build_report, new_discovery_id
from app.form_discovery.models import DiscoveredField, DiscoveryReport, RawPageScan
from app.mapping_review.digest import sha256_hex

_REQUIRED = frozenset({"required", "visually_indicated"})
# Reason for a reviewed file field the portal removed after the user attached a file themselves.
FILE_REPLACED = "file_attached_by_you"


@dataclass
class Unresolved:
    attest_key: str
    field: DiscoveredField
    reason: str


@dataclass
class Inspection:
    problems: list[str] = field(default_factory=list)
    message: str = ""
    live: DiscoveryReport | None = None
    fingerprint: str = ""
    company: str = ""
    job_title: str = ""
    verified_count: int = 0
    unresolved: list[Unresolved] = field(default_factory=list)
    control: SubmitControl | None = None
    warnings: list[str] = field(default_factory=list)
    attested_unverifiable: int = 0
    removed_files: list[DiscoveredField] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _fail(result: Inspection, codes: list[str], message: str) -> Inspection:
    result.problems = sorted(set(codes))
    result.message = message
    return result


def _reason_for(item: DiscoveredField) -> str:
    if live_is_restricted(item):
        return "restricted"
    if item.discovery_status == "unsupported":
        return "unsupported"
    if item.discovery_status == "ambiguous":
        return "ambiguous"
    return "manual_or_unmapped"


def unresolved_required(live: DiscoveryReport, resolved_live_ids: set[str],
                        removed_files: list[DiscoveredField] | None = None) -> list[Unresolved]:
    """Visible, enabled-or-not required controls that JobCopilot did not fill and verify, followed by
    every reviewed file field the portal replaced after a manual upload (required or not: JobCopilot
    cannot tell why it disappeared, so the user must attest each one)."""
    seen: Counter[str] = Counter()
    result: list[Unresolved] = []
    for item in sorted(live.fields, key=lambda f: f.sequence):
        if item.discovery_status == "informational" or item.field_id in resolved_live_ids:
            continue
        if item.required not in _REQUIRED or not item.visible:
            continue
        digest = signature_digest(item)[:16]
        seen[digest] += 1
        result.append(Unresolved(attest_key=f"{digest}:{seen[digest]}", field=item, reason=_reason_for(item)))
    for item in sorted(removed_files or [], key=lambda f: f.sequence):
        digest = signature_digest(item)[:16]
        seen[digest] += 1
        result.append(Unresolved(attest_key=f"{digest}:{seen[digest]}", field=item, reason=FILE_REPLACED))
    return result


def _mismatch_message(comparison) -> str:
    parts = []
    if comparison.removed_labels:
        parts.append("removed: " + "; ".join(comparison.removed_labels))
    if comparison.added_labels:
        parts.append("added: " + "; ".join(comparison.added_labels))
    detail = f" ({' | '.join(parts)})" if parts else ""
    return f"The live form no longer matches the reviewed form{detail}."


def binding_digest(*, submission_id: str, execution_id: str, review_id: str, token_digest: str, app_key: str,
                   company: str, job_title: str, fingerprint: str, unresolved_keys: list[str], control_name: str,
                   control_form_index: int, verified_count: int, form_action_host: str | None) -> str:
    """Everything the user's final confirmation is bound to. Any change gives a different digest."""
    return sha256_hex({
        "submission_id": submission_id, "execution_id": execution_id, "review_id": review_id,
        "approval_token_digest": token_digest, "application_key": app_key, "company": company,
        "job_title": job_title, "page_fingerprint": fingerprint, "unresolved": sorted(unresolved_keys),
        "submit_control": [control_name, control_form_index], "verified_filled": verified_count,
        "form_action_host": form_action_host,
    })


def inspect(page: Page, handoff: ExecutionHandoff, scanner: Callable[[Page], RawPageScan], *,
            attested: set[str] | None = None) -> Inspection:
    """Inspect the live page. ``attested`` is the set of unresolved keys the user claims to have completed;
    when given, their presence is checked wherever that is possible without reading protected answers."""
    result = Inspection()
    verified = handoff.verified
    try:
        live = build_report(scanner(page), discovery_id=new_discovery_id(), requested_url=handoff.application_url)
    except Exception:
        return _fail(result, ["live_inspection_failed"], "The live page could not be inspected.")
    result.live = live

    if live.discovery_status == "blocked":
        codes = [issue.code for issue in live.issues if issue.severity == "blocking"] or ["gate_present"]
        return _fail(result, codes, "A gate is present on the page (CAPTCHA, login, password, one-time code or "
                                    "redirect). Handle it yourself, then prepare the submission again.")
    if live.discovery_status == "failed":
        return _fail(result, [issue.code for issue in live.issues] or ["live_inspection_failed"],
                     "The live page could not be inspected reliably.")
    try:
        check_application_url(live.final_url)
    except ApprovalGateError:
        return _fail(result, ["redirect_host_not_allowed"], "The page is not an allowed Greenhouse page.")
    mismatch = identity_mismatch(verified.report, live)
    if mismatch is not None:
        return _fail(result, [mismatch], "The live page is not the application that was reviewed.")

    comparison = compare_structure(verified.report, live, [e.field_id for e in verified.entries()],
                                   tolerate_removed_files=True,
                                   operated_ids={operation.field_id for operation in handoff.operations})
    if not comparison.ok:
        return _fail(result, comparison.problems, _mismatch_message(comparison))
    result.removed_files = comparison.removed_files
    result.fingerprint = page_fingerprint(live, comparison.removed_files)
    if result.fingerprint != handoff.fingerprint:
        return _fail(result, ["page_changed_since_fill"], "The page changed after it was filled. Run a new review.")

    entries = {entry.field_id: entry for entry in verified.entries()}
    problems: list[str] = []
    resolved_live_ids: set[str] = set()
    for operation in handoff.operations:
        entry, live_field = entries.get(operation.field_id), comparison.pairs.get(operation.field_id)
        if entry is None or live_field is None:
            problems.append("approved_field_missing")
            continue
        if ineligibility(verified.approved_field(operation.field_id), entry) is not None:
            problems.append("restricted_or_unsupported_field_was_filled")
            continue
        target = resolve_target(page, live_field)
        if target.locator is None:
            problems.append(f"approved_field_{target.problem or 'unlocatable'}")
            continue
        ok, _reason = readback_verifier.verify(operation, target)
        if not ok:
            problems.append("approved_value_changed")
            continue
        resolved_live_ids.add(live_field.field_id)
    if problems:
        return _fail(result, problems, "A field no longer holds its approved value, or cannot be checked. "
                                       "JobCopilot does not repair it; fix it yourself and prepare again.")
    result.verified_count = len(handoff.operations)
    if result.verified_count == 0:
        return _fail(result, ["nothing_verified"], "No automatically filled field could be verified.")

    company_title = job_identity(live.page_title)
    if company_title[0] is None or company_title[1] is None:
        return _fail(result, ["job_identity_not_identified"],
                     "The company and job title could not be identified from the page.")
    result.job_title, result.company = company_title[0], company_title[1]

    result.unresolved = unresolved_required(live, resolved_live_ids, comparison.removed_files)
    if attested is not None:
        problems = _attestation_problems(page, result, attested)
        if problems:
            return _fail(result, problems, "A field you said you completed is empty or cannot be checked.")

    control = find_submit_control(page)
    if isinstance(control, SubmitProblem):
        return _fail(result, [control.code], "The submit control could not be identified uniquely. "
                                              "Submit it yourself in the browser window, or fix the page and retry.")
    if control.form_action_host is not None and not _allowed_host(control.form_action_host):
        return _fail(result, ["form_action_host_not_allowed"], "The form would post outside Greenhouse.")
    form_indexes = {comparison.pairs[o.field_id].form_index for o in handoff.operations}
    if form_indexes != {control.form_index}:
        return _fail(result, ["submit_form_mismatch"], "The submit control belongs to a different form than the filled fields.")
    result.control = control
    result.warnings = sorted({issue.code for issue in live.issues if issue.severity != "blocking"})
    return result


def _attestation_problems(page: Page, result: Inspection, attested: set[str]) -> list[str]:
    """Presence-only check (never exposes a value) for attested fields that are not restricted."""
    problems: list[str] = []
    for item in result.unresolved:
        if item.attest_key not in attested:
            continue
        if (item.reason in {"restricted", FILE_REPLACED} or item.field.sensitive
                or selector_for(item.field) is None):
            result.attested_unverifiable += 1  # protected or not machine-checkable: attestation only
            continue
        target = resolve_target(page, item.field)
        if target.locator is None:
            problems.append("attested_field_unlocatable")
        elif not target.preexisting:
            problems.append("attested_field_empty")
    return problems


def _allowed_host(host: str) -> bool:
    return host == "greenhouse.io" or host.endswith(".greenhouse.io")
