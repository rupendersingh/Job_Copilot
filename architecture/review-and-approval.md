# Human Review and Mapping Approval SOP (Milestone 7)

2026-11-26 profile mapping amendment: supplied address facts and exact salary
aliases can now produce additional eligible proposals. Existing profile/rule
fingerprinting invalidates earlier approvals; nothing is auto-approved. Newly
imported exact answers still require the normal per-field decision. Unsupported
Workday widgets remain undecidable. No M17 approval bypass is introduced.

## M14 extension (authorized 2026-11-25)

Workday reviews start from `POST /discovery-browser/review`, using a fresh,
server-owned scan of the current browser page. The shared service accepts an
optional page binding, display label and read-only freshness callback; ordinary
Greenhouse reviews retain their original behavior. Workday reports supplied to
generic `POST /reviews` without the binding are refused. See
[Workday SOP](workday.md#milestone-14-mapping-and-page-review) for step eligibility
and safety-switch precedence. The signed snapshot additionally binds the page
structure/identity hash. Every review operation runs freshness validation;
failure wipes values/decisions/artifact with reason `page_changed`. One live review,
HMAC, expiry and profile/rules invalidation remain unchanged. `ReviewView.page_label`
identifies the Workday step in the UI. No Workday artifact can pass the existing
Greenhouse execution URL gate. The app returns review responses with `no-store`.
Historical "no browser" statements below describe M7's default flow; M14's callback
uses the discovery browser adapter without importing browser code into this package.

## Goal and scope

Let the user inspect the Milestone 6 mapping proposals for one discovered form,
approve, reject, correct, or hand off each eligible one, and end with a **signed,
verifiable approval artifact**. The artifact is consumed by controlled Greenhouse execution or the page-bound Workday filling flow. A proposal is not approval; only an explicit user
decision, recorded by the server, is.

Out of scope for Milestone 7 itself (filling was later authorized separately as Milestone 8; see `architecture/application-execution.md`): any browser interaction or form filling, resume
upload, submission, CAPTCHA/combobox/date-year handling, LLM use, profile editing,
SQLite or file persistence of review data, application status tracking.

## Preconditions

- A `DiscoveryReport` (Milestone 5 output) supplied by the user.
- A valid local profile (`candidate_data/profile.yaml`, loaded through `ProfileService`).
- No browser is opened at any point.

## Module layout (`app/mapping_review/`)

| Module | Responsibility |
|---|---|
| `models.py` | Pydantic contracts: `DecisionRequest`, `DecisionRecord`, `ReviewView`, `FieldReview`, `ReviewSummary`, `ApprovalArtifact`, `VerificationResult`. All reject unknown keys. |
| `digest.py` | Canonical JSON, profile fingerprint, mapping-rules version, per-field and snapshot digests. Pure. |
| `corrections.py` | Server-side validation of a user-typed correction for a control. Never echoes the value. |
| `service.py` | `MappingReviewService`: in-memory sessions, decisions, completion, signing, verification, invalidation, expiry. |
| `routes.py` | `build_router(get_service)`: JSON API and server-rendered HTML routes. |

Templates: `app/templates/mapping_review/` (`base`, `new`, `review`, `error`). Stylesheet: `app/static/review.css`.
The UI is plain server-rendered forms (POST then redirect). HTMX is not vendored in this milestone (see Limitations).

## Routes

| Route | Purpose |
|---|---|
| `GET /reviews/new` | HTML page to paste a discovery report (JSON). |
| `POST /reviews` | Start a review. Body: a `DiscoveryReport` as JSON, or form field `discovery_json`. JSON gives 201 + `ReviewView`; a form gives 303 to the review page. The **server** maps the report; no mapping is accepted from the client. |
| `GET /reviews/{id}` | `ReviewView` (JSON) or the review screen (when `Accept` includes `text/html`). |
| `POST /reviews/{id}/fields/{field_id}/decision` | One decision: `{"action": "approve"\|"reject"\|"correct"\|"manual"\|"reopen", "value": "<only with correct>"}`. |
| `POST /reviews/{id}/complete` | Seal the review and issue the `ApprovalArtifact`. |
| `POST /reviews/{id}/verify` | JSON body: an `ApprovalArtifact` to verify. A form post verifies the review's own artifact and shows the result. |

HTTP codes: 404 unknown review/field/profile; 409 not allowed, conflict, incomplete, sealed, invalidated, unusable
profile; 410 expired; 422 malformed request, invalid correction, invalid report; 403 tampered artifact or cross-origin
POST; 413 oversize body. Messages never contain candidate values.

## Review model

Only a result with Milestone 6 `mapping_status = matched` is **eligible** (it has a verified proposed value and a profile
source). Every other field is shown with its reason and needs no decision:

| Mapper status | Shown as | Decisions accepted |
|---|---|---|
| `matched` | Proposed (until decided) | approve, reject, correct\*, manual, then reopen |
| `manual_required`, `unmapped` | Manual handling / Unmapped | none (answer in the form yourself) |
| `unsupported` | Unsupported controls | none; approval cannot make a control fillable |
| `restricted` | Restricted fields (no value shown) | none, never |
| `informational` | Informational | none |

\* Correct is offered only for text, email, tel, url, textarea, select and radio controls, and never for a file/resume
reference. Only matched fields can be corrected; a field with no proposed value stays manual.

Eligibility is re-checked on **every** decision (`_ineligibility`): restricted status/classification/sensitive flag,
informational, unsupported or non-fillable control, non-`supported` discovery status, non-`matched` status, or a blank
value or missing source each refuse the decision. These guards overlap deliberately.

Decisions recorded: `approved` (value = the proposal, source `candidate_profile`), `user_corrected` (value = the
validated correction, source `user_provided_for_this_application`), `rejected`, `manual`. Each `DecisionRecord` stores the
review id, discovery id, field id, the original mapping result and its digest, the profile fingerprint, the mapping-rules
version, the snapshot digest, the approved value and source, and a timestamp.

Conflicts: repeating the identical decision is a no-op; a different decision on a decided field is refused (409) until the
user explicitly `reopen`s it. After completion no decision can change.

### Corrections

Validated against the discovered control, then stored only in the review. They never touch the profile.
Rules: non-blank, no control characters (newlines only in textarea), at most 255 characters (4000 for textarea), email
shape, phone characters, an http(s) URL (canonical form), or exactly one enabled option label (for select/radio, the
option's own label is stored). A correction equal to the proposal is refused (use approve). Errors do not echo the value.

### Status

`pending` (eligible fields, none decided), `partially_reviewed`, `complete` (sealed; artifact issued),
`invalidated`, `expired`. `ready_to_complete` is true when no eligible field is pending and discovery was not blocked.
A review is never `complete` while an eligible field is pending, and a blocked or failed discovery cannot be completed.
Summary counts: total, eligible, approved, corrected, rejected, manual-chosen, pending, manual-required, unmapped,
unsupported, restricted, informational. Restricted and unsupported fields stay visible in every state.

## Approval integrity

**Snapshot digest.** SHA-256 over canonical JSON (sorted keys, no whitespace) of: format version, discovery id, profile
fingerprint, mapping-rules version, and for every field its field digest and mapping-result digest. Keyed by field id, so
order does not matter. Volatile values (`mapping_id`, `mapped_at`) are excluded, so re-mapping unchanged inputs gives the
same digest.

**Profile fingerprint.** SHA-256 of the canonical JSON of the whole validated profile. Any profile change, relevant or
not, changes it (conservative by design). It is one-way and exposes no content.

**Mapping-rules version.** `rules-<24 hex>` computed on demand from the alias registry, schema-gap labels, the restricted
field rules, the forbidden-source list, and `REVIEW_RULES_REVISION`. Editing any rule changes it.

**Approval artifact.** Issued by `complete`. It holds the ids, digests, fingerprint, rules version, `completed_at`,
`expires_at`, the approved fields (value, source, result digest, decision time), and every field **not** approved with a
reason (`rejected_by_user`, `manual_chosen_by_user`, `manual_required`, `unmapped`, `unsupported`, `restricted`,
`informational`), so each discovered field is accounted for. Not-approved entries carry no values.

**Signature.** `token = "v1." + HMAC-SHA256(key, canonical_json(artifact without token))`. The key is
`secrets.token_bytes(32)` generated when the service is created, so it is per process, never stored, never logged, and a
restart makes every outstanding artifact unverifiable. No earlier signing mechanism existed in the project (searched
BLAST.md, the SOPs and the code), so none was reused. The comparison is constant-time.

**Verification** (`verify`, `POST /reviews/{id}/verify`), in order, each failure a distinct reason:
1. `token_invalid`: the recomputed HMAC differs (any edited value, field, digest, id, or expiry; a swapped review or discovery id).
2. `unknown_review`: no such review in memory (restart, purge, or a different process).
3. Revalidation against the current state (below): `invalidated`.
4. `expired`: the session expired or `expires_at` has passed.
5. `not_complete`: the review's own artifact does not match the presented one.

A client-submitted flag is never trusted: the server holds the decisions, recomputes the signature, and re-derives the
mapping.

## Invalidation

On **every** request that touches a live review (view, decide, complete, verify) the service reloads the profile and
re-maps the stored discovery report. The review becomes `invalidated` (decisions, values and artifact discarded, a
tombstone kept) when:

| Reason | Trigger |
|---|---|
| `profile_changed` | the profile fingerprint differs |
| `profile_unavailable` | the profile is missing or invalid |
| `mapping_rules_changed` | the mapping-rules version differs |
| `mapping_changed` | any field's mapping-result digest differs, or fields were added or removed |
| `superseded` | the user started another review (one live review at a time, per BLAST) |

Field identity and classification are fixed for a review because the discovery report is stored with it; a changed
discovery is a **new** review with a new snapshot digest. An artifact is bound to its review id and discovery id by the
signature, so it cannot be reused for another discovery. Corrected values are fixed once the review is sealed and are
covered by the signature, so editing one invalidates the artifact. Invalidation is final: start a new review.

## Transient state and lifecycle

- State lives only in `MappingReviewService` memory. No SQLite, no files, no logs, no browser storage; the browser
  receives only what the server renders.
- At most one live review. Starting another supersedes (invalidates and wipes) the previous one.
- Session TTL is 60 minutes from creation (absolute, not sliding). Expiry is checked on every call. An expired or
  invalidated session is **wiped** (discovery report, mapping, decisions, artifact, digest) and kept as a small tombstone
  (ids, status, reason, times) for 1 hour so the user sees "expired" or "invalidated", then purged. At most 20 tombstones
  are kept. Cleanup is lazy (on each call); there is no background thread.
- An application restart empties memory and changes the signing key: all reviews and approvals are gone.
- The artifact exists in the response to `complete`, in the review page, and in the in-memory session. The user may copy
  it; copies are only verifiable while the originating process, review and state are intact.

## Security notes

- The profile is only read. Tests assert its bytes and mtime are unchanged after corrections and completion.
- Restricted values are never shown, never approved, never in the artifact. The work-authorization and sponsorship
  profile facts are never read by this package.
- Jinja2 autoescaping is on; tests confirm a hostile label is escaped.
- Cross-site browser POSTs are refused (`Origin` must match `Host`). Review ids are unguessable (`uuid4`).
- Form bodies are parsed with the standard library (no `python-multipart` dependency).
- The discovery report is client-supplied and not signed (Milestone 5 has no signing). An approval therefore proves what
  the user reviewed, not that the report really came from the live page.

## Failure and handoff

Unknown, expired, invalidated, or sealed reviews and illegal decisions return the errors above and change nothing.
Anything the tool cannot answer safely (restricted, unsupported, missing, unmapped) is handed to the user to answer
in the form themselves.

## Tests (`tests/test_mapping_review.py`, 74 cases, no browser)

Screen rendering and escaping; every field shown; values, sources, confidence and explanations; restricted values never
exposed; restricted and unsupported fields undecidable (including a forged "matched combobox"); approve, reject, correct
(valid and invalid, select exact option); profile unchanged; unverified AI answer unavailable; missing values manual;
status and summary maths; incomplete and blocked reviews cannot complete; digest determinism and sensitivity; changed
profile, rules, mapping and discovery invalidate; 12 tamper variants rejected; reuse across discovery rejected; restart;
supersede; expiry, wipe and purge; duplicate and conflicting decisions; HTML form flow; cross-origin refusal; no files,
SQLite changes, or log records; static check for browser/SQLite/logging/network/file-write/fill calls.

## Acceptance criteria

A valid human-reviewed artifact can be produced and verified; every invalidation case is rejected; restricted and
unsupported fields cannot be approved; nothing is persisted; all earlier tests still pass.

## Known limitations

- HTMX is not used. Wiring it needs a vendored `htmx.min.js` (no CDN is used for a local-first app) and was not authorized
  as a new asset; forms work without JavaScript. Adding `hx-boost` later needs no server change.
- Only matched fields can be corrected; a field with no proposed value (for example a missing phone number) cannot be
  filled by typing a value into the review. It stays manual. A future decision could allow user-entered values there.
- Whole-profile fingerprint: editing an unrelated profile fact invalidates the review. This is deliberately conservative.
- Two reviews cannot be open at once; starting a new one discards the old one.
- The artifact has a 60-minute lifetime and is verifiable only inside the issuing process.
- The discovery report is not authenticated (see Security notes).
- No live browser or end-to-end run was performed; results come from synthetic fixtures.
- Review screen layout was not checked in a real browser, only through rendered HTML in tests.

## Milestone 8 consumer (added 2026-11-10; no change to the approval lifecycle, HMAC or invalidation rules)

The approval artifact is now consumed by `app/application_execution/` (`architecture/application-execution.md`).
Exactly one method was added to `MappingReviewService`: `approved_discovery(artifact)`. It runs the full `verify` first
(signature, review, expiry, profile and rules freshness) and only then returns a deep copy of the reviewed discovery
snapshot, so the executor can compare it with the live page without trusting a client-supplied report. It changes no
state. The "discovery report is not authenticated" limitation above is addressed for filling by a live-page check
(reopen the reviewed URL, fresh discovery, canonical-fingerprint comparison), not by signing the report. The artifact is
re-verified at execution start, on every view before filling, and at confirmation.

## Workday approval consumer (M15)

The discovery-browser service consumes server-owned approval through `MappingReviewService.use_approval`, taking review lock before browser lock. One fill attempt consumes the Workday review, including failure/timeout. The browser worker never calls back into the review service. Resume preview is bound to the same completed review and exact unchanged file; upload still requires separate confirmation. New scans/reviews/page changes invalidate earlier approval. See [Workday workflow](workday.md#approved-filling-and-upload) for supported steps, widget evidence and checks. M16 stores only separate review/fill event metadata; approval contents stay transient.
