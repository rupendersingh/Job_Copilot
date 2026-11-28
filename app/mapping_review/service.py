"""Transient review and approval of field mappings (Milestone 7).

State lives only in this object's memory. Nothing is written to SQLite, files,
or logs, no browser is used, and the candidate profile is only ever read.

Trust model
-----------
* The server runs the Milestone 6 mapper itself. A client supplies only a
  discovery report and decisions (an action and, for corrections, a value). No
  status, confidence, or approval flag from a client is trusted.
* Every request re-derives the current mapping from the stored discovery report
  and the *current* profile and rules. If the profile, the rules, or any field's
  mapping differ from what was reviewed, the review is invalidated and its
  decisions are discarded.
* Completing a review issues an ``ApprovalArtifact`` signed with HMAC-SHA256.
  The key is random per process, so a restart invalidates every outstanding
  approval. Verification checks the signature, the in-memory review, expiry, and
  freshness against the current profile and rules.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit
from typing import TypeVar

ApprovalUseResult = TypeVar("ApprovalUseResult")

from app.candidate_profile.models import CandidateProfile
from app.candidate_profile.service import ProfileError, ProfileNotFoundError, ProfileService
from app.field_mapping.mapper import map_fields
from app.field_mapping.models import FieldMappingResult, MappingReport
from app.field_mapping.service import MappingProfileInvalidError, MappingProfileNotFoundError
from app.form_discovery.models import DiscoveredField, DiscoveryReport
from app.mapping_review import digest
from app.mapping_review.corrections import CORRECTABLE_CONTROLS, CorrectionInvalidError, validate_correction
from app.mapping_review.models import (
    ApprovalArtifact,
    ApprovedFieldEntry,
    DecisionAction,
    DecisionRecord,
    DecisionRequest,
    FieldReview,
    FieldReviewStatus,
    InvalidationReason,
    NotApprovedEntry,
    NotApprovedReason,
    ReviewGroup,
    ReviewSummary,
    ReviewView,
    VerificationReason,
    VerificationResult,
)

DEFAULT_SESSION_TTL = timedelta(minutes=60)
TOMBSTONE_TTL = timedelta(hours=1)
MAX_TOMBSTONES = 20
MAX_FIELDS = 500
_DISCOVERY_ID = re.compile(r"^discovery_[A-Za-z0-9_]{1,64}$")
_NON_FILLABLE = {"combobox", "unsupported", "hidden", "button"}
_TOKEN_PREFIX = "v1."


# --------------------------------------------------------------------------
# Errors (the API layer maps these to HTTP codes; none echo candidate values)
# --------------------------------------------------------------------------


class ReviewError(Exception):
    """Base class for review failures."""


class ReviewStartError(ReviewError):
    """The discovery report cannot be reviewed (422)."""


class ReviewNotFoundError(ReviewError):
    """No such review: unknown, purged, or lost in a restart (404)."""


class FieldNotFoundError(ReviewError):
    """The review has no such field (404)."""


class ReviewExpiredError(ReviewError):
    """The review session has expired (410)."""


class ReviewInvalidatedError(ReviewError):
    """The review was invalidated; decisions were discarded (409)."""

    def __init__(self, reason: InvalidationReason | None) -> None:
        super().__init__(f"The review was invalidated ({reason or 'unknown'}). Start a new review.")
        self.reason = reason


class ReviewSealedError(ReviewError):
    """The review is already complete; decisions can no longer change (409)."""


class DecisionNotAllowedError(ReviewError):
    """The field is not eligible for that decision (409)."""


class DecisionConflictError(ReviewError):
    """A different decision already exists; reopen the field first (409)."""


class DecisionInvalidError(ReviewError):
    """The decision request is malformed or its value is unacceptable (422)."""


class ReviewIncompleteError(ReviewError):
    """The review cannot be completed yet (409)."""


class ApprovalVerificationError(ReviewError):
    """An approval artifact did not verify. ``reason`` says why."""

    def __init__(self, reason: VerificationReason) -> None:
        super().__init__(f"Approval verification failed: {reason}.")
        self.reason = reason


# --------------------------------------------------------------------------
# In-memory session
# --------------------------------------------------------------------------


class _Session:
    def __init__(self, *, review_id: str, report: DiscoveryReport, mapping: MappingReport, profile_fp: str,
                 rules_version: str, snapshot: str, created_at: datetime, expires_at: datetime) -> None:
        self.review_id = review_id
        self.discovery_id = report.discovery_id
        self.created_at = created_at
        self.expires_at = expires_at
        self.state: str = "active"  # active | expired | invalidated
        self.invalidation_reason: InvalidationReason | None = None
        self.purge_at: datetime | None = None
        self.profile_version: int | None = mapping.profile_version
        self.mapping_status: str = mapping.mapping_status
        self.profile_fp: str | None = profile_fp
        self.rules_version: str | None = rules_version
        self.snapshot: str | None = snapshot
        self.report: DiscoveryReport | None = report
        self.mapping: MappingReport | None = mapping
        self.decisions: dict[str, DecisionRecord] = {}
        self.artifact: ApprovalArtifact | None = None
        self.freshness_check: Callable[[], bool] | None = None
        self.page_label: str | None = None

    def wipe(self) -> None:
        """Drop everything that holds candidate values."""
        self.report = None
        self.mapping = None
        self.decisions = {}
        self.artifact = None
        self.snapshot = None
        self.freshness_check = None


class MappingReviewService:
    """Owns the lifecycle of at most one live review at a time (BLAST: one application at a time)."""

    def __init__(
        self,
        profile_path: Path,
        *,
        profile_service: ProfileService | None = None,
        ttl: timedelta = DEFAULT_SESSION_TTL,
        tombstone_ttl: timedelta = TOMBSTONE_TTL,
        clock: Callable[[], datetime] | None = None,
        signing_key: bytes | None = None,
    ) -> None:
        self._profile_path = profile_path
        self._profiles = profile_service or ProfileService()
        self._ttl = ttl
        self._tombstone_ttl = tombstone_ttl
        self._clock = clock or (lambda: datetime.now(UTC))
        # Random per process: a restart makes every previously issued approval unverifiable.
        self._key = signing_key if signing_key is not None else secrets.token_bytes(32)
        self._sessions: dict[str, _Session] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ API

    def start(self, report: DiscoveryReport, *, page_binding: str | None = None,
              freshness_check: Callable[[], bool] | None = None,
              page_label: str | None = None) -> ReviewView:
        """Map ``report`` against the current profile and open a review.

        Any earlier live review is invalidated (``superseded``) and wiped.
        """
        self._check_report(report)
        host = (urlsplit(report.requested_url).hostname or "").lower()
        if (host == "myworkdayjobs.com" or host.endswith(".myworkdayjobs.com")) and (
                page_binding is None or freshness_check is None):
            raise ReviewStartError("Start Workday reviews from the current discovery browser page.")
        with self._lock:
            now = self._now()
            self._sweep(now)
            profile = self._load_profile()
            report = report.model_copy(deep=True)
            mapping = map_fields(report, profile)
            profile_fp = digest.profile_fingerprint(profile)
            rules = digest.mapping_rules_version()
            snapshot = digest.snapshot_digest(
                discovery_id=report.discovery_id, profile_fp=profile_fp, rules_version=rules,
                fields=report.fields, results=mapping.results,
            )
            if page_binding is not None:
                snapshot = digest.sha256_hex({"snapshot": snapshot, "page_binding": page_binding})
            for existing in self._sessions.values():
                if existing.state == "active":
                    self._invalidate(existing, "superseded", now)
            session = _Session(
                review_id=f"review_{uuid4().hex}", report=report, mapping=mapping, profile_fp=profile_fp,
                rules_version=rules, snapshot=snapshot, created_at=now, expires_at=now + self._ttl,
            )
            self._sessions[session.review_id] = session
            session.freshness_check = freshness_check
            session.page_label = page_label
            self._trim_tombstones()
            return self._view(session)

    def view(self, review_id: str) -> ReviewView:
        with self._lock:
            session = self._current(review_id)
            return self._view(session)

    def decide(self, review_id: str, field_id: str, request: DecisionRequest) -> ReviewView:
        with self._lock:
            session = self._current(review_id)
            self._require_active(session)
            if session.artifact is not None:
                raise ReviewSealedError("The review is complete; decisions can no longer change. Start a new review.")
            assert session.report is not None and session.mapping is not None
            field = self._field(session, field_id)
            result = self._result(session, field_id)
            existing = session.decisions.get(field_id)

            if request.action == "reopen":
                if existing is None:
                    raise DecisionNotAllowedError("This field has no decision to reopen.")
                del session.decisions[field_id]
                return self._view(session)

            reason = _ineligibility(result, field)
            if reason is not None:
                raise DecisionNotAllowedError(reason)

            record = self._record(session, field, result, request)
            if existing is not None:
                if existing.decision == record.decision and existing.approved_value == record.approved_value:
                    return self._view(session)  # idempotent repeat
                raise DecisionConflictError(
                    "A different decision already exists for this field. Reopen the field first to change it.")
            session.decisions[field_id] = record
            return self._view(session)

    def complete(self, review_id: str) -> ApprovalArtifact:
        """Seal the review and issue its signed approval artifact."""
        with self._lock:
            session = self._current(review_id)
            self._require_active(session)
            if session.artifact is not None:
                return session.artifact  # idempotent
            assert session.mapping is not None and session.report is not None
            if session.mapping.mapping_status == "blocked":
                raise ReviewIncompleteError(
                    "The discovery was blocked or failed, so nothing can be approved. Resolve it and start a new review.")
            pending = self._count(session)["pending"]
            if pending:
                raise ReviewIncompleteError(f"{pending} eligible field(s) still need a decision.")
            session.artifact = self._build_artifact(session)
            return session.artifact

    def use_approval(self, review_id: str,
                     action: Callable[[ApprovalArtifact, DiscoveryReport], ApprovalUseResult]) -> ApprovalUseResult:
        """Keep a completed approval stable while a synchronous consumer uses it.

        The consumer must follow review-lock then browser-lock ordering and must
        not call this service from the browser worker thread.
        """
        with self._lock:
            session = self._current(review_id)
            self._require_active(session)
            if session.artifact is None:
                raise ReviewIncompleteError("Complete the review before filling.")
            artifact = session.artifact.model_copy(deep=True)
            return action(artifact, self.approved_discovery(artifact))

    def verify(self, artifact: ApprovalArtifact) -> VerificationResult:
        """Return a valid result, or raise ``ApprovalVerificationError`` with the reason."""
        with self._lock:
            if not hmac.compare_digest(self._sign(artifact).encode(), artifact.token.encode("utf-8", "replace")):
                raise ApprovalVerificationError("token_invalid")
            now = self._now()
            self._sweep(now)
            session = self._sessions.get(artifact.review_id)
            if session is None:
                raise ApprovalVerificationError("unknown_review")
            if session.state == "active":
                self._revalidate(session, now)
            if session.state == "expired":
                raise ApprovalVerificationError("expired")
            if session.state == "invalidated":
                raise ApprovalVerificationError("invalidated")
            if session.artifact is None or not hmac.compare_digest(
                    session.artifact.token.encode(), artifact.token.encode("utf-8", "replace")):
                raise ApprovalVerificationError("not_complete")
            if now >= artifact.expires_at:
                raise ApprovalVerificationError("expired")
            return VerificationResult(valid=True, reason="valid", review_id=session.review_id,
                                      discovery_id=session.discovery_id, checked_at=now)

    def approved_discovery(self, artifact: ApprovalArtifact) -> DiscoveryReport:
        """Return a copy of the discovery snapshot the user reviewed (Milestone 8 input).

        Read-only accessor. The artifact is fully verified first (signature, review,
        expiry, freshness), so a snapshot is released only for a valid approval; any
        failure raises ``ApprovalVerificationError``. No review state changes.
        """
        with self._lock:
            self.verify(artifact)
            session = self._sessions.get(artifact.review_id)
            if session is None or session.state != "active" or session.report is None:
                raise ApprovalVerificationError("unknown_review")
            return session.report.model_copy(deep=True)

    # ------------------------------------------------------------ internals

    def _now(self) -> datetime:
        return self._clock().astimezone(UTC).replace(microsecond=0)

    def _check_report(self, report: DiscoveryReport) -> None:
        if not isinstance(report, DiscoveryReport):
            raise ReviewStartError("A validated discovery report is required.")
        if not _DISCOVERY_ID.match(report.discovery_id):
            raise ReviewStartError("The discovery report has an invalid discovery_id.")
        if len(report.fields) > MAX_FIELDS:
            raise ReviewStartError(f"The discovery report has more than {MAX_FIELDS} fields.")
        ids = [field.field_id for field in report.fields]
        if len(set(ids)) != len(ids):
            raise ReviewStartError("The discovery report contains duplicate field ids.")

    def _load_profile(self) -> CandidateProfile:
        try:
            return self._profiles.load(self._profile_path)
        except ProfileNotFoundError:
            raise MappingProfileNotFoundError(
                f"Candidate profile not found at {self._profile_path}. Create it from candidate_data/profile.example.yaml."
            ) from None
        except ProfileError:
            raise MappingProfileInvalidError(
                "The candidate profile could not be read or is invalid. Details are withheld so candidate data "
                "is not exposed.") from None

    def _sweep(self, now: datetime) -> None:
        for session in list(self._sessions.values()):
            if session.state == "active" and now >= session.expires_at:
                session.state = "expired"
                session.wipe()
                session.purge_at = now + self._tombstone_ttl
            elif session.purge_at is not None and now >= session.purge_at:
                del self._sessions[session.review_id]

    def _trim_tombstones(self) -> None:
        dead = [s for s in self._sessions.values() if s.state != "active"]
        for session in sorted(dead, key=lambda s: s.created_at)[: max(0, len(dead) - MAX_TOMBSTONES)]:
            del self._sessions[session.review_id]

    def _invalidate(self, session: _Session, reason: InvalidationReason, now: datetime) -> None:
        session.state = "invalidated"
        session.invalidation_reason = reason
        session.wipe()
        session.purge_at = now + self._tombstone_ttl

    def _current(self, review_id: str) -> _Session:
        """Return the session after expiry and staleness checks (it may now be a tombstone)."""
        now = self._now()
        self._sweep(now)
        session = self._sessions.get(review_id)
        if session is None:
            raise ReviewNotFoundError("Review not found. It may have expired, been replaced, or been lost in a restart.")
        if session.state == "active":
            self._revalidate(session, now)
        return session

    def _require_active(self, session: _Session) -> None:
        if session.state == "expired":
            raise ReviewExpiredError("The review session expired. Start a new review.")
        if session.state == "invalidated":
            raise ReviewInvalidatedError(session.invalidation_reason)

    def _revalidate(self, session: _Session, now: datetime) -> None:
        """Invalidate the review if anything it was bound to has changed."""
        assert session.report is not None and session.mapping is not None
        if session.freshness_check is not None:
            try:
                fresh = session.freshness_check()
            except Exception:
                fresh = False
            if not fresh:
                self._invalidate(session, "page_changed", now)
                return
        try:
            profile = self._load_profile()
        except (MappingProfileNotFoundError, MappingProfileInvalidError):
            self._invalidate(session, "profile_unavailable", now)
            return
        if digest.profile_fingerprint(profile) != session.profile_fp:
            self._invalidate(session, "profile_changed", now)
            return
        if digest.mapping_rules_version() != session.rules_version:
            self._invalidate(session, "mapping_rules_changed", now)
            return
        current = map_fields(session.report, profile)
        before = {r.field_id: digest.result_digest(r) for r in session.mapping.results}
        after = {r.field_id: digest.result_digest(r) for r in current.results}
        if before != after:
            self._invalidate(session, "mapping_changed", now)

    # -- fields and decisions

    def _field(self, session: _Session, field_id: str) -> DiscoveredField:
        assert session.report is not None
        for field in session.report.fields:
            if field.field_id == field_id:
                return field
        raise FieldNotFoundError("The review has no such field.")

    def _result(self, session: _Session, field_id: str) -> FieldMappingResult:
        assert session.mapping is not None
        for result in session.mapping.results:
            if result.field_id == field_id:
                return result
        raise FieldNotFoundError("The review has no such field.")

    def _record(self, session: _Session, field: DiscoveredField, result: FieldMappingResult,
                request: DecisionRequest) -> DecisionRecord:
        assert session.profile_fp and session.rules_version and session.snapshot
        approved_value: str | None = None
        value_source = None
        if request.action == "correct":
            try:
                corrected = validate_correction(field, request.value)
            except CorrectionInvalidError as error:
                raise DecisionInvalidError(str(error)) from None
            if result.value_kind == "artifact_reference":
                raise DecisionInvalidError("A reference to a local file cannot be corrected with typed text.")
            if corrected == result.proposed_value:
                raise DecisionInvalidError("The correction equals the proposed value; use approve instead.")
            decision, approved_value, value_source = "user_corrected", corrected, "user_provided_for_this_application"
        else:
            if request.value is not None:
                raise DecisionInvalidError("A value is accepted only with the 'correct' action.")
            if request.action == "approve":
                decision, approved_value, value_source = "approved", result.proposed_value, "candidate_profile"
            elif request.action == "reject":
                decision = "rejected"
            else:
                decision = "manual"
        return DecisionRecord(
            review_id=session.review_id, discovery_id=session.discovery_id, field_id=field.field_id,
            decision=decision,  # type: ignore[arg-type]
            original_result=result, original_result_digest=digest.result_digest(result),
            candidate_source_path=result.candidate_source_path, approved_value=approved_value,
            value_source=value_source, profile_fingerprint=session.profile_fp,
            mapping_rules_version=session.rules_version, snapshot_digest=session.snapshot, decided_at=self._now(),
        )

    # -- summary and view

    def _field_status(self, session: _Session, result: FieldMappingResult) -> FieldReviewStatus:
        if result.mapping_status == "matched":
            decision = session.decisions.get(result.field_id)
            if decision is None:
                return "pending"
            return {"approved": "approved", "user_corrected": "user_corrected",
                    "rejected": "rejected", "manual": "manual_chosen"}[decision.decision]  # type: ignore[return-value]
        return result.mapping_status  # type: ignore[return-value]

    def _count(self, session: _Session) -> dict[str, int]:
        assert session.mapping is not None
        counts: dict[str, int] = {k: 0 for k in (
            "pending", "approved", "user_corrected", "rejected", "manual_chosen", "manual_required",
            "unmapped", "unsupported", "restricted", "informational")}
        for result in session.mapping.results:
            counts[self._field_status(session, result)] += 1
        return counts

    def _summary(self, session: _Session) -> ReviewSummary:
        assert session.mapping is not None
        c = self._count(session)
        eligible = c["pending"] + c["approved"] + c["user_corrected"] + c["rejected"] + c["manual_chosen"]
        return ReviewSummary(
            total_fields=len(session.mapping.results), eligible=eligible, approved=c["approved"],
            corrected=c["user_corrected"], rejected=c["rejected"], manual_chosen=c["manual_chosen"],
            pending=c["pending"], manual_required=c["manual_required"], unmapped=c["unmapped"],
            unsupported=c["unsupported"], restricted=c["restricted"], informational=c["informational"],
            ready_to_complete=c["pending"] == 0 and session.mapping.mapping_status != "blocked",
        )

    def _review_status(self, session: _Session, summary: ReviewSummary | None):
        if session.state == "expired":
            return "expired"
        if session.state == "invalidated":
            return "invalidated"
        if session.artifact is not None:
            return "complete"
        assert summary is not None
        decided = summary.eligible - summary.pending
        return "pending" if decided == 0 else "partially_reviewed"

    def _view(self, session: _Session) -> ReviewView:
        summary = self._summary(session) if session.state == "active" else None
        fields = self._field_reviews(session) if session.state == "active" else []
        return ReviewView(
            page_label=session.page_label,
            review_id=session.review_id, discovery_id=session.discovery_id,
            mapping_status=session.mapping_status, review_status=self._review_status(session, summary),
            invalidation_reason=session.invalidation_reason, created_at=session.created_at,
            expires_at=session.expires_at, profile_version=session.profile_version,
            snapshot_digest=session.snapshot, summary=summary, fields=fields, approval=session.artifact,
        )

    def _field_reviews(self, session: _Session) -> list[FieldReview]:
        assert session.report is not None and session.mapping is not None
        results = {r.field_id: r for r in session.mapping.results}
        sealed = session.artifact is not None
        views = []
        for field in sorted(session.report.fields, key=lambda f: f.sequence):
            result = results[field.field_id]
            status = self._field_status(session, result)
            decision = session.decisions.get(field.field_id)
            if sealed:
                actions: list[DecisionAction] = []
            elif decision is not None:
                actions = ["reopen"]
            elif _ineligibility(result, field) is None:
                actions = ["approve", "reject", "manual"]
                if field.control_type in CORRECTABLE_CONTROLS and result.value_kind != "artifact_reference":
                    actions.insert(2, "correct")
            else:
                actions = []
            views.append(FieldReview(
                field_id=field.field_id, field_label=result.field_label, control_type=result.control_type,
                required_status=result.required_status, review_status=status, group=_GROUPS[status],
                mapping_status=result.mapping_status,
                # Restricted results never carry a value (model invariant); belt and braces.
                proposed_value=None if result.safety_classification == "restricted" else result.proposed_value,
                candidate_source_path=result.candidate_source_path, match_basis=result.match_basis,
                confidence=result.confidence, safety_classification=result.safety_classification,
                restricted_category=result.restricted_category, explanation=result.explanation,
                issue_codes=[issue.code for issue in result.issues],
                option_labels=[o.label for o in field.options if not o.is_placeholder and not o.disabled],
                approved_value=decision.approved_value if decision else None,
                value_source=decision.value_source if decision else None, allowed_actions=actions,
                decided_at=decision.decided_at if decision else None,
            ))
        return views

    # -- artifact

    def _build_artifact(self, session: _Session) -> ApprovalArtifact:
        assert session.report is not None and session.mapping is not None
        assert session.profile_fp and session.rules_version and session.snapshot
        results = {r.field_id: r for r in session.mapping.results}
        approved: list[ApprovedFieldEntry] = []
        skipped: list[NotApprovedEntry] = []
        for field in sorted(session.report.fields, key=lambda f: f.sequence):
            result = results[field.field_id]
            decision = session.decisions.get(field.field_id)
            if decision is not None and decision.decision in {"approved", "user_corrected"}:
                assert decision.approved_value is not None and decision.value_source is not None
                approved.append(ApprovedFieldEntry(
                    field_id=field.field_id, field_label=result.field_label, control_type=result.control_type,
                    decision=decision.decision, approved_value=decision.approved_value,  # type: ignore[arg-type]
                    value_source=decision.value_source, candidate_source_path=decision.candidate_source_path,
                    result_digest=decision.original_result_digest, decided_at=decision.decided_at,
                ))
            else:
                skipped.append(NotApprovedEntry(
                    field_id=field.field_id, field_label=result.field_label, control_type=result.control_type,
                    reason=_not_approved_reason(result, decision),
                ))
        unsigned = ApprovalArtifact(
            review_id=session.review_id, discovery_id=session.discovery_id, snapshot_digest=session.snapshot,
            profile_fingerprint=session.profile_fp, mapping_rules_version=session.rules_version,
            completed_at=self._now(), expires_at=session.expires_at, total_fields=len(session.report.fields),
            approved_fields=approved, not_approved_fields=skipped, token="unsigned",
        )
        return unsigned.model_copy(update={"token": self._sign(unsigned)})

    def _sign(self, artifact: ApprovalArtifact) -> str:
        payload = digest.canonical_json(artifact.model_dump(mode="json", exclude={"token"}))
        return _TOKEN_PREFIX + hmac.new(self._key, payload, hashlib.sha256).hexdigest()


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------

_GROUPS: dict[str, ReviewGroup] = {
    "pending": "proposed", "approved": "approved", "user_corrected": "approved", "rejected": "rejected",
    "manual_chosen": "manual_required", "manual_required": "manual_required", "unmapped": "unmapped",
    "unsupported": "unsupported", "restricted": "restricted", "informational": "informational",
}


def _ineligibility(result: FieldMappingResult, field: DiscoveredField) -> str | None:
    """Why a field cannot receive an approve/reject/correct/manual decision, or ``None``.

    Only a standard-safety, supported, fillable, matched proposal is eligible.
    This is checked on every decision regardless of what the client sent.
    """
    if result.mapping_status == "restricted" or result.safety_classification == "restricted" or field.sensitive:
        return "Restricted fields (credentials, work authorization, sponsorship, citizenship, demographic, " \
               "disability, veteran, EEO) cannot be approved, corrected, or overridden. Answer them yourself in the form."
    if result.mapping_status == "informational":
        return "This is not a question field; there is nothing to review."
    if result.mapping_status == "unsupported" or result.control_type in _NON_FILLABLE \
            or field.discovery_status != "supported":
        return "This control is unsupported and stays manual; approving it cannot make it fillable."
    if result.mapping_status != "matched":
        return "There is no safe proposed value for this field. Handle it manually in the form."
    if not (result.proposed_value and result.proposed_value.strip()) or not result.candidate_source_path:
        return "There is no verified proposed value for this field. Handle it manually in the form."
    return None


def _not_approved_reason(result: FieldMappingResult, decision: DecisionRecord | None) -> NotApprovedReason:
    if decision is not None:
        return "rejected_by_user" if decision.decision == "rejected" else "manual_chosen_by_user"
    return result.mapping_status  # type: ignore[return-value]
