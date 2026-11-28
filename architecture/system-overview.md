# System Overview

## Current Workday implementation (2026-11-26)

M15 is authorized and in progress, not complete/accepted. Approved current-page
text filling now reuses the temporary discovery browser, completed signed review,
shared execution helpers and read-back verification. Explicit fill confirmation
is required; existing values stay untouched and each review permits one attempt.
M15.2's static safety check is implemented and focused-tested. Dropdowns, dates,
resume upload, multi-page tracking and Workday submission remain unavailable.
M16/M17 are unstarted; M14 acceptance is not recorded. Greenhouse contracts below
are unchanged. This supersedes older Workday status text below. See [Workday SOP](workday.md).

## Workday boundary (2026-11-25)

The V2 amendment in `BLAST.md` section 16 authorizes a staged Workday extension.
M12.2 facts and five sanitized fixtures were accepted by the user on 2026-11-23;
M12.3's [Workday SOP](workday.md) and Milestone 12 overall were accepted on the same date.
Milestone 13 was accepted on 2026-11-23 and adds a temporary headed browser at
`/discovery-browser`, manual sign-in/navigation, and read-only provider-specific
current-page scanning. M14, authorized 2026-11-25, connects supported captured
steps to the shared mapping and signed per-page review, with live structure checks.
Workday filling, multi-page tracking and submission remain unavailable. Existing Greenhouse
execution contracts below remain unchanged. M15–M17 require separate authorization;
unobserved Workday behavior remains
unsupported/manual. Evidence gaps and the current safety-rule precedence are
listed in the SOP and accepted fixture facts record.

## Goal and scope

JobCopilot V1 prepares one Greenhouse application at a time using verified local candidate facts. It supports human review, approved-value filling, and browser read-back verification. *Amended 2026-11-10 (Milestone 9, user-authorized): after a completed fill and an explicit per-application confirmation on a final-review screen, JobCopilot may perform one native submit click; the original manual-submission wording is historical.*

## System boundary

- Local runtime: Python 3.11 FastAPI application with a server-rendered Jinja2 plain-forms UI (originally planned with HTMX; HTMX not used and needs separate approval as of 2026-11-10), local files, SQLite, and Playwright/Chromium.
- External boundary: a user-supplied public Greenhouse application page.
- Candidate facts: local user-maintained YAML profile only, validated at the local file boundary with Pydantic. The Milestone 4 profile service reports invalid/missing data explicitly and atomically saves only validated explicit edits. Facts are user-supplied or explicitly verified; AI-generated content remains unverified until approved.
- No React or other frontend framework, cloud hosting, multi-user operation, credential storage, login automation, CAPTCHA/OTP bypass, or automatic submission.

## Data flow

```text
User URL -> FastAPI/orchestration -> job reader -> SQLite job record
                                  -> Playwright -> Greenhouse page -> form discovery
Candidate profile -------------------------------> field mapping -> human review (M7: transient, signed approval artifact)
Signed approval artifact (future, separately authorized) -> controlled filler -> browser read-back verification
Verified run -> final review + explicit confirmation -> ONE controlled submit click (M9) -> portal evidence -> local outcome row
Execution and submission state changes -> application tracking (M10) -> SQLite runs + events -> local history screen (+ user report)
```

## Components and boundaries

| Component | Responsibility | Boundary |
|---|---|---|
| FastAPI and orchestration | Validate requests, sequence approved use cases, enforce state transitions | Does not contain ATS selectors or invent facts. |
| Job intelligence | Read accessible page HTML; deterministically normalize and locally persist job facts and extraction issues | Does not modify profile facts, infer facts, retain raw HTML, or inspect forms. |
| Candidate profile | Load, validate, preserve, update, and atomically save local user-verified YAML facts and approved reusable answers | Never invents facts, silently discards existing facts, stores credentials, or exposes profile data outside the local runtime. |
| Playwright adapter | Launch/close browser; inspect and interact with supported controls | Does not decide what information is true. |
| Form discovery (Milestone 5, `app/form_discovery/`) | Read-only inspection of one Greenhouse page: controls, labels, required state, accessible options, visibility, gates, and uncertainty. Returns a transient `DiscoveryReport` via `POST /form-discoveries` or `python -m app.form_discovery` | Does not read control values, fill, click, upload, submit, read candidate data, or persist any result. Runs one discovery at a time. |
| Field mapping (Milestone 6, `app/field_mapping/`) | Deterministically propose a candidate-profile source for each discovered field (exact normalized labels, controlled alias registry, verified reusable answers, resume reference), and report restricted, unsupported, missing, and ambiguous fields with explanations. Returns a transient `MappingReport` via `POST /field-mappings` | Does not use a browser, fill, upload, approve, invent values, map restricted fields, use unverified answers, modify the profile, persist or log results, or use fuzzy/semantic/LLM matching. See `architecture/field-mapping.md`. |
| Human review and approval (Milestone 7, `app/mapping_review/`) | Server-rendered review screen and JSON API over a transient review session: show every discovered field with its proposed value, source, match basis, confidence, safety class and explanation; accept approve, reject, correct (validated, this application only), manual and reopen decisions for eligible (`matched`) fields; issue an HMAC-signed `ApprovalArtifact` bound to a snapshot digest of the discovery, profile fingerprint and mapping-rules version; re-verify on every request and invalidate on any change; expire and wipe after 60 minutes. See `architecture/review-and-approval.md` | Does not use a browser, fill, upload, submit, edit the profile, persist or log review data, approve restricted or unsupported fields, trust any client-supplied status or approval flag, or hide unresolved, restricted, or unsupported fields. |
| Application execution (Milestone 8, `app/application_execution/`) | Verify a Milestone 7 approval artifact through the review service, reopen the exact reviewed Greenhouse URL, take a fresh read-only discovery, compare its structure with the reviewed snapshot by canonical fingerprint, build a value-free preview, and (only after explicit confirmation) fill approved supported fields (text, email, tel, url, textarea, native select, radio, checkbox, checkbox group, and the one approved resume with its own confirmation), reading every value back. Explicit state machine; one operation at a time; a dedicated browser-owning thread; transient results via `POST /executions` and related routes. See `architecture/application-execution.md` | Never submits, clicks a button, presses a key, runs page scripts, overwrites a pre-existing value, touches restricted or unsupported fields, trusts a client flag, selector or status, bypasses CAPTCHA/login/OTP, persists browser state or results, or reports success without read-back. |
| Application submission (Milestone 9, `app/application_submission/`) | After a completed Milestone 8 fill: re-verify the approval, the live page identity and structure and every filled value; list required fields the user must have completed; show a final review; on the user's explicit, digest-bound confirmation make one atomic database claim and ONE native submit click; require positive portal evidence before recording `submitted`; otherwise `submission_unknown` (never retried). Persists outcome rows only. See `architecture/application-submission.md` | Never submits without that confirmation, at startup, in the background, twice, or by key press, script or direct HTTP; never solves or bypasses CAPTCHA/login/OTP; never answers restricted questions; never stores form values, credentials or HTML. |
| Application tracking (Milestone 10, `app/application_tracking/`) | Record every run (one Milestone 8 execution and its Milestone 9 reviews) and every state transition with timestamp, reason code and references in SQLite; mark in-flight runs `interrupted` at startup; serve the local history and detail screens (`GET /applications`, `GET /applications/{run_id}`); store the user's own outcome report (`POST /applications/{run_id}/report`) separately from technical state. See `architecture/application-tracking.md` | Never starts, retries, restarts or submits anything; never touches a browser; never writes `application_submissions` or copies its state; never infers a user report from a technical state or a technical state from a user report; never stores form values, candidate data, credentials or HTML; a tracking failure never changes the fill or the submission (it is shown on the history screen). |
| Form filler (`fill_executor.py`) | Fill explicitly approved values only | Never submits. |
| Verification (`readback_verifier.py`) | Read live values and compare with approved values | Never treats an attempted fill as success. |
| SQLite repository | Persist jobs, runs, decisions, transitions, and evidence references | Never stores plaintext secrets or excessive sensitive content. |
| Application tracking (conceptual row; implemented above) | Record user-reported outcome | Never claims submission without user report. |
| Local-retention process | Remove expired evidence, logs, and temporary files according to the approved policy. *Status 2026-11-12 (Milestone 11 review): not implemented, and nothing exists for it to act on — the application writes no logs, screenshots, evidence files or temporary files; the only persisted artefacts are the SQLite history (kept until the user deletes it) and the user's own profile and resumes.* | Never deletes candidate profiles, resumes, or application history automatically. |

## Safety and handoff behavior

The run must stop as `blocked` when it encounters CAPTCHA, OTP, login, account creation, a password field, an ambiguous or unanswered required field, unsupported controls or multi-step flow, or uncertain browser/network state. A technical failure becomes `failed`; it must never be represented as success.

*Milestone 11 (2026-11-12):* a browser window the user closes is detected (idle-time liveness probe) and never reported as open; an overrunning browser step is told to stop and its operation ends `failed`; a persisted `submission_unknown` outcome can be viewed and reconciled by the user after a restart, so an interrupted attempt no longer locks an application for ever. Details in `architecture/application-execution.md`, `application-submission.md` and `application-tracking.md`.

## Implementation guardrails

- Keep the V1 a modular monolith, not microservices.
- Keep ATS-specific selectors inside the browser/ATS adapter boundary.
- Use typed contracts at system boundaries when implementation is approved.
- Keep local evidence to the minimum needed and exclude sensitive local artifacts from version control.
- Retain screenshots, evidence, and logs for 30 days; delete successful temporary files after processing and failed-run temporary files after 7 days. Never persist cookies, passwords, OTPs, or authentication sessions.
- Build each workflow only after documenting its SOP, tests, and acceptance criteria.
- The `candidate_data/profile.example.yaml` file is a placeholder-only template. Private `candidate_data/profile.yaml` and `candidate_data/resumes/` stay local and are ignored by version control.
