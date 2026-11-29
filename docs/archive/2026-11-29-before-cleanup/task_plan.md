# JobCopilot V1 Task Plan

## Project controls

**Current update, 2026-11-26:** M15 is authorized and in progress; M15.2 is
implemented and verified, while M15.1 and resume upload remain partial/pending.
M14 acceptance is not recorded; M16/M17 remain unstarted and unauthorized.
This supersedes older status paragraphs below. Regression and status/handoff
updates wait for the user's milestone-completion confirmation. This interim
update is separately authorized by "Update the documents" and is not acceptance.

**2026-11-26 profile mapping amendment:** user authorized using the supplied
legacy profile to resolve pending mappings. Optional address lines/postal code
and exact salary-question mapping are added; existing facts and answers are
preserved. Supplied current salary/relocation facts and human-authored answer-bank
entries can become exact reusable answers, with provenance respected. Workday
custom widgets and repeatable steps remain manual. M14 still awaits acceptance;
M15–M17 remain unstarted. Verification: **572 passed, 1 known warning in 866.12s**;
compilation passed; private profile checked against offline fixtures (7 My
Information and 2 Questions proposals). Nothing filled or submitted.

- Scope authority: `BLAST.md`.
- Execution rule: complete one authorized task at a time; do not advance automatically.
- V1 outcome: prepare one Greenhouse application for human review; the user performs final submission.
- Current status: Milestones 1–7 are complete and accepted (Milestone 5 accepted 2026-11-09 with documented limitations; Milestone 6 accepted 2026-11-09; Milestone 7 accepted 2026-11-10). **Milestone 6 — Field Mapping: ACCEPTED 2026-11-09.** **Milestone 7 — Human Review and Mapping Approval: ACCEPTED 2026-11-10** (implemented 2026-11-09 under explicit user authorization; review and approval only; browser UI verification 61/61 checks passed; full regression 289 passed, 1 warning). **Milestone 8 — Application Form Filling: AUTHORIZED 2026-11-10 and IMPLEMENTED 2026-11-10 (awaiting user acceptance; no live Greenhouse run yet; full regression 364 passed, 1 warning).** Milestone 9 and every later milestone need separate explicit authorization; automatic submission is never authorized. UI architecture decision (current, 2026-11-10): FastAPI + Jinja2 plain HTML forms (POST then redirect). HTMX is not used and must not be introduced in V1 without separate approval.
- **Status update 2026-11-10 (supersedes the line above where they differ):** Milestone 8 ACCEPTED by the user on 2026-11-10. **Milestone 9 — Controlled Application Submission: AUTHORIZED and IMPLEMENTED 2026-11-10, awaiting user acceptance** (full regression 431 passed, 1 warning after the review corrections; headed UI verification 25/25; mutation checks 12/12 then 11/11 killed; non-submitting live check done; no real application submitted). The user's authorization amends the "user performs final submission" rule: one native submit click is allowed after explicit per-application confirmation (BLAST.md §13). Milestone 10 and later need separate explicit authorization.
- **Status update 2026-11-11:** Milestone 9 — Controlled Application Submission: **ACCEPTED by the user on 2026-11-11** (as corrected on 2026-11-10). Milestones 1-9 are accepted. Milestone 10 and later need separate explicit authorization.
- **Status update 2026-11-11 (later):** Numbering decided by the user's authorization: **Milestone 10 = Application Tracking** (the original "Milestone 8 — Application tracking" item), **Milestone 11 = Reliability and V1 Acceptance** (the original "Milestone 9" item; NOT authorized). **Milestone 10 — Application Tracking: AUTHORIZED and IMPLEMENTED 2026-11-11, awaiting user acceptance** (29 new tests; full regression 460 passed, 1 warning; headless UI check 16/16 with synthetic data). SOP: `architecture/application-tracking.md`.
- **Status update 2026-11-11:** Milestone 10 — Application Tracking: **ACCEPTED by the user on 2026-11-11.** **Milestones 1–10 are accepted.**
- **Status update 2026-11-12:** Milestone 11 — Reliability and V1 Acceptance was **AUTHORIZED by the user on 2026-11-11** (after the Milestone 10 acceptance) and **IMPLEMENTED on 2026-11-12; awaiting the user's acceptance of V1.** Two reliability defects were corrected (closed browser window reported as open; a persisted `submission_unknown` could never be reconciled after a restart). 18 new tests in `tests/test_reliability.py`; supervised live end-to-end validation 18/18 with synthetic data and no submission; exact regression results in `progress.md`. No later milestone exists in the V1 plan; V1 acceptance is the user's decision.
- **Status update 2026-11-12, later (latest; supersedes the lines above where they differ):** Milestone 11 — Reliability and V1 Acceptance: **FORMALLY ACCEPTED by the user on 2026-11-12. Milestones 1–11 are formally accepted. JobCopilot V1 is ACCEPTED.** Accepted state: full regression **478 passed, 1 known warning** (Starlette TestClient deprecation); `compileall -q app` exit 0; supervised end-to-end validation **18/18 steps**, synthetic data, **no actual Submit click**. All known limitations and unresolved observations recorded for Milestone 11 (M11.4, M11.5 and `findings.md`) are retained and were not waived. **No real employer application has been submitted.** This acceptance record changed documentation only (no code, tests, schema, dependencies or runtime behavior). No further milestone exists in the V1 plan; any further work needs separate explicit user authorization.
- Milestone 5 test pages (user decisions, 2026-11-09): primary `https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us`; secondary `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`.
- Discovery storage decision (user, 2026-11-09): transient only; temporary `discovery_<id>` / `field_<discovery_id>_<seq>` identifiers.

## Ordered milestones

### Milestone 0 — Project control and blueprint

- [x] Add and read `BLAST.md`.
- [x] Create project memory records and initial architecture SOPs.
- [x] Record the V1 scope, contracts, lifecycle, and open decisions.
- [x] Confirm FastAPI + Jinja2 + HTMX as the V1 UI approach. *HISTORICAL, superseded 2026-11-10: UI architecture decision (current, 2026-11-10): FastAPI + Jinja2 plain HTML forms (POST then redirect). HTMX is not used and must not be introduced in V1 without separate approval.*
- [x] Approve the YAML candidate-profile schema and Pydantic validation.
- [x] Approve the local data-retention policy.
- [x] Explicitly authorize Milestone 1.

Acceptance criteria: an approved blueprint, documented conceptual contracts, an ordered task plan, and no application automation code.

### Milestone 1 — Foundation

Dependencies: approved Milestone 0 decisions and explicit user authorization.

- [x] Create a Python 3.11 virtual environment.
- [x] Add deliberately managed dependencies to `requirements.txt`.
- [x] Create the minimal FastAPI application and `/health` endpoint.
- [x] Add and run a health-endpoint test.
- [x] Add setup instructions and `.gitignore`.

Acceptance criteria: the app starts locally and the automated health test passes.

### Milestone 2 — Link and browser foundation

Dependencies: Milestone 1 complete.

- [x] Add Playwright browser lifecycle support.
- [x] Install and launch Chromium.
- [x] Open a public test page manually in the system default browser. Chrome successfully loaded the supplied Greenhouse page on 2026-11-08. This was a manual check, not Playwright.
- [x] Open a public test page through Playwright and capture its title and URL. Earlier attempts failed with `ERR_NETWORK_ACCESS_DENIED`. On 2026-11-09, Playwright opened the primary Greenhouse page and read its title ("Job Application for Lead QA Engineer at VML/WPP Enterprise Solutions") during Milestone 5 discovery runs.
- [x] Capture title and URL from a deterministic local smoke page through Playwright.
- [x] Handle browser launch, navigation, and shutdown errors.

Acceptance criteria: a repeatable browser smoke test passes without a logged-in profile. The local Playwright smoke test passes and the public page loads manually in system Chrome. The Playwright public-page step was verified on 2026-11-09, so no waiver is needed.

### Milestone 3 — Job intelligence

Dependencies: Milestones 1–2 complete.

- [x] Accept one job URL through the typed `POST /jobs` request boundary.
- [x] Read accessible rendered job-page content through the temporary browser reader.
- [x] Extract company, title, location, experience requirements, required skills, responsibilities, and employment type into the typed Job record.
- [x] Validate and persist the normalized record in local SQLite, then retrieve it by ID.
- [x] Report missing, ambiguous, and malformed job information as explicit extraction issues.

Acceptance criteria: met by deterministic fixture/API verification. A job can be loaded, normalized, validated, persisted, and retrieved locally. Public HTTP(S) URL extraction is implemented but not verified in the isolated Codex Playwright environment because it denies external network access.

### Milestone 4 — Candidate profile

Dependencies: approved candidate profile schema; create the exact Pydantic models only when this milestone is authorized.

- [x] Finalize the approved version-1 profile schema in typed Pydantic models.
- [x] Add a fictional `candidate_data/profile.example.yaml` only.
- [x] Load, validate, update, atomically save, and reload a local user-provided profile.
- [x] Track schema version and reusable-answer verification/provenance.
- [x] Exclude real profiles and resumes from version control.

Acceptance criteria: met. Profile facts load reliably; missing required structure, invalid types, malformed YAML, invalid dates, and unverified AI answers are explicit errors. Optional candidate values remain `null` without fabrication.

### Milestone 5 — Greenhouse form discovery

Dependencies: Milestones 2–4 complete.

Authorized by the user on 2026-11-09 (Milestone 5 only).

- [x] Open a user-supplied Greenhouse application URL (`POST /form-discoveries`, or `python -m app.form_discovery <url> [--headed]`).
- [x] Discover the supported text, email, telephone, URL, textarea, select, radio, checkbox, and file controls where present, with their labels, label source, required state (including unknown and visually-indicated), options, visibility, and disabled state. Hidden inputs and buttons are reported as informational. Current values are deliberately not read (approved read-only scope).
- [x] Detect unsupported controls (other input types, comboboxes without DOM options, custom ARIA/contenteditable) and access gates (visible CAPTCHA, password, OTP, login path, unexpected redirect).
- [x] Return a structured result **transiently** (approved decision: no SQLite, files, screenshots, or DOM snapshots). IDs: `discovery_<uuid hex>` and `field_<discovery_id>_<sequence>`.
- [x] Deterministic synthetic-fixture tests cover every required scenario (53 discovery tests; full suite 71 passed on 2026-11-09).
- [x] User-supervised live discovery on the primary test page (2026-11-09): 37 controls, 12 supported, 0 ambiguous, 6 unsupported, 19 informational. Reproduced by the agent; 11 supported + 1 restricted after the credential rule. The earlier unsupervised 41-control result is historical.
- [x] Live discovery on the secondary page (Guidepoint, `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`, supervised, headed, 2026-11-09): 44 controls, 13 supported, 0 ambiguous, 9 unsupported, 22 informational.
- [x] Credential-like fields ("Website Password (if applicable)") are `sensitive` and `restricted`, with regression tests. Never mapped or filled.
- [x] Approved 2026-11-09: invisible reCAPTCHA is a warning and a visible challenge blocks; a bounded pre-scan wait of at most 2 seconds (passive, no interaction) is implemented and tested; comboboxes and date-year inputs stay `unsupported` for manual handling.
- [x] Latest live results with the wait (agent run, headed, 2026-11-09): primary 41 controls (11 supported, 0 ambiguous, 8 unsupported, 21 informational, 1 restricted); secondary 48 controls (13 / 0 / 11 / 24). The pre-wait supervised figures (37 and 44) are kept in findings.md as history.
- [x] **Milestone 5 ACCEPTED by the user (2026-11-09).** Full suite: 81 passed. Accepted limitations: combobox options are not discovered; date-year inputs are unsupported; only the main frame is inspected; multi-page wizards are unsupported; invisible CAPTCHA detection is timing-dependent despite the wait; credential fields are restricted and cannot be mapped or filled.

Acceptance criteria: discovery is repeatable on agreed test pages and correctly flags gated or unsupported controls. Met on synthetic fixtures. On the primary page, repeated runs gave identical structure (37 controls, 0 ambiguous; an earlier unsupervised run saw 41). Both agreed pages now have supervised results (see findings.md). Accepted by the user on 2026-11-09.

### Milestone 6 — Field mapping

Dependencies: Milestones 4–5 complete. Authorized by the user on 2026-11-09 (Milestone 6 only). SOP: `architecture/field-mapping.md`.

- [x] Map form fields deterministically to candidate-profile paths (`app/field_mapping/`; exact normalized labels, controlled alias registry, real profile paths, no fuzzy or semantic matching, no LLM).
- [x] Return an explicit status for every discovered field (`matched`, `manual_required`, `unmapped`, `restricted`, `unsupported`, plus `informational` for non-question controls so nothing is dropped).
- [x] Keep proposals and approvals separate: a `MappingReport` holds proposals only; no approval field or action exists (Milestone 7).
- [x] Restricted-field registry (credentials, work authorization, sponsorship, citizenship/immigration, race, gender, disability, veteran, other protected/EEO) that no alias, control type, or profile fact can override. "Website Password (if applicable)" stays restricted.
- [x] Only verified reusable answers are proposed; `ai_generated`/unverified answers never are.
- [x] Resume reference identified as an artifact reference only; no upload.
- [x] Transient: no SQLite, files, logs, or profile changes. Trigger: `POST /field-mappings` (no GET).
- [x] Tests: 134 new in `tests/test_field_mapping.py` covering all 24 required areas; full suite 215 passed, 1 warning (2026-11-09).
- [x] User acceptance of Milestone 6 (stated by the user in the Milestone 7 authorization, 2026-11-09).

Acceptance criteria: no field value is silently guessed. Met on synthetic fixtures. Known limitations (see the SOP): no first/last-name fields in the profile schema (those labels are manual); choice controls need an exact option match; comboboxes stay manual; `willing_to_relocate`, history, education, and skills are not mapped; the restricted registry is label-based, so Milestone 7 human review is the backstop.

### Milestone 7 — Human review and mapping approval

Dependencies: Milestone 6 accepted. Authorized by the user on 2026-11-09 (**review and approval only**; no filling). SOP: `architecture/review-and-approval.md`. The original "controlled filling" scope of this milestone is split out; the user calls it "Milestone 8 — Application Form Filling" and it is **not authorized**. Numbering of the later milestones below is unchanged pending the user's decision.

- [x] Server-rendered review screen (FastAPI + Jinja2) separating proposed, approved, rejected, manual-required, unmapped, unsupported, restricted, and informational fields; every discovered field shown with label, id, control, required status, proposed value, profile source, match basis, confidence, safety class, explanation, and review status.
- [x] Decisions: approve, reject, correct (validated, labelled user-provided for this application, never written to the profile), manual, reopen; restricted and unsupported fields accept none.
- [x] Pydantic review and approval contracts bound to discovery id, field id, original mapping result, profile fingerprint, mapping-rules version, and a snapshot digest.
- [x] HMAC-SHA256 signed `ApprovalArtifact` (per-process random key); verification endpoint; invalidation on profile, rules, or mapping change; superseded and expired reviews rejected.
- [x] Transient: in-memory sessions (60-minute TTL, wiped on expiry or invalidation, lost on restart); no SQLite, files, logs, browser interaction, or profile writes.
- [x] Tests: 74 new in `tests/test_mapping_review.py`; full suite 289 passed, 1 warning (2026-11-09).
- [x] `jinja2` added to `requirements.txt` (approved stack; it was not installed).
- [x] Browser UI acceptance verification, 2026-11-10: 61/61 checks passed in headless Chromium against a synthetic profile and report; full regression 289 passed, 1 warning.
- [x] User acceptance of Milestone 7 (formally accepted by the user, 2026-11-10). Decision recorded: Jinja2 plain forms are retained; HTMX is not used and will not be introduced in V1 without separate approval. Documented limitations remain in force (see `architecture/review-and-approval.md`). Milestone 8 (Application Form Filling) is NOT authorized.

Acceptance criteria: a valid human-reviewed approval artifact can be produced and verified; restricted and unsupported fields cannot be approved; stale, tampered, expired, or cross-discovery approvals are rejected. Met on synthetic fixtures. Limitations: HTMX not used (plain forms; retained by decision), only matched fields can be corrected, whole-profile fingerprint is conservative, discovery reports are not authenticated. *Update 2026-11-10: the screen has since been checked in a real browser (61/61).* See the SOP.

### Controlled filling — the user's "Milestone 8 — Application Form Filling" (**IMPLEMENTED 2026-11-10; awaiting user acceptance**)

*Numbering note (2026-11-10): the section below titled "Milestone 8 — Application tracking" uses the original BLAST numbering and is historical; the user's "Milestone 8" is this filling milestone. Later milestones are not renumbered pending the user's decision.* SOP: `architecture/application-execution.md`.

- [x] Enforce the approval artifact before filling (`approval_gate.py`; re-verified at start, on view, and on confirmation).
- [x] Live page verification: reopen the exact reviewed URL, gates, identity (host, path, title), fresh read-only discovery, canonical structural fingerprint, abort on any material mismatch.
- [x] Preview with no candidate values; explicit runtime confirmation (`confirm_fill`) and a separate one for a document upload (`confirm_upload`).
- [x] Fill approved, supported, non-restricted fields only (text, email, tel, url, textarea, native select, radio, checkbox, checkbox group, and the one approved resume); pre-existing values are never overwritten or exposed.
- [x] Read every value back (per field, then a final pass); stop on the first failure; report filled/skipped/manual/restricted/unsupported/failed/mismatch per field; never report ready unless every attempted field is verified.
- [x] Explicit state machine, one operation at a time, cancellation, browser released on block/cancel/failure/shutdown, window left open after a fill for the user, never submits.
- [x] Transient: no SQLite, files, screenshots, logs, or profile writes (tested).
- [x] Tests: 75 new in `tests/test_application_execution.py` (real Chromium, synthetic pages); full suite 364 passed, 1 warning (2026-11-10).
- [x] Live Greenhouse verification (partial): one supervised headed run on the Guidepoint page, 2026-11-10, synthetic data; 3 fields filled and read back, nothing submitted. Resume upload, pre-existing values and blocked gates were not exercised live.
- [x] User acceptance of Milestone 8 (2026-11-10).

Acceptance criteria: a valid approval is required; the live page is verified against the reviewed page; a preview and explicit confirmation precede any change; only approved compatible fields change; restricted and unsupported fields stay untouched; read-back succeeds for every attempted field; nothing is submitted; browser resources are handled safely. Met on synthetic fixtures. Limitations: see the SOP (no live run, strict structural comparison, comboboxes/date-year/iframes/wizards manual, checkbox support dormant because the mapper proposes no checkbox values, no correction flow for pre-existing values).

### Milestone 9 — Controlled Application Submission (authorized 2026-11-10)

Dependencies: accepted Milestone 8; explicit user authorization (given 2026-11-10).

- [x] SOP `architecture/application-submission.md`; scope amendment recorded in `BLAST.md` §13.
- [x] Pre-submission gates re-checked live (approval, identity, structure, read-back, unresolved required fields).
- [x] Final review screen and explicit, digest-bound confirmation (Jinja2 plain forms).
- [x] One native submit click; unique submit control; no Enter, script or direct HTTP.
- [x] Positive portal evidence before `submitted`; `submission_unknown` never retried; user reconciliation.
- [x] Persistent duplicate protection (SQLite partial UNIQUE index, atomic claim, restart recovery).
- [x] Tests, mutation checks, headed UI verification with a local receiver.
- [x] User review and acceptance of Milestone 9 (2026-11-11).
- [x] 2026-11-17 user-authorized correction: a file the user attached themselves (portal replaced the file input) is tolerated at final inspection and must be attested (`file_attached_by_you`); everything else stays strict. Awaiting the user's acceptance and a supervised live re-check.

Acceptance criteria: see the authorization's completion gate; no real employer application submitted during development.

### Milestone 10 — Application Tracking (authorized 2026-11-11; IMPLEMENTED 2026-11-11; ACCEPTED by the user 2026-11-11)

Dependencies: accepted Milestones 1–9; explicit user authorization (given 2026-11-11). SOP: `architecture/application-tracking.md`. This is the original plan's "Milestone 8 — Application tracking" item under its decided number.

- [x] M10.1 Persist application runs and state transitions: tables `application_runs` and `application_run_events` (foreign key, CHECK-constrained states, atomic transition + event, idempotent `initialize()` in the FastAPI lifespan, restart recovery to `interrupted`); one run per Milestone 8 execution with review, discovery, execution, submission, job and previous-run references; safe reason codes for blocked, failed, cancelled and interrupted outcomes; the Milestone 9 row is referenced, never duplicated.
- [x] M10.2 Local history screen (`GET /applications`) and detail view with timeline (`GET /applications/{run_id}`), Jinja2 plain forms, existing CSS; empty and unavailable states; navigation links from the review and filling pages.
- [x] M10.3 User-reported outcome (`not_reported | reported_submitted | reported_not_submitted`, timestamp, note) stored and shown separately from technical state; never inferred either way; `submission_unknown` stays unknown until Milestone 9 reconciliation.
- [x] M10.4 Failed, blocked, cancelled, incomplete, interrupted and unknown runs can be opened with last state, timestamps, reason, references, whether the technical outcome is known and whether the user reported. No retry, restart or resubmission feature.
- [x] Tests: 29 new in `tests/test_application_tracking.py`; full regression 460 passed, 1 warning (2026-11-11); headless UI check 16/16 (synthetic data, real app).
- [x] User acceptance of Milestone 10 (2026-11-11). Accepted with 460 passed, 1 known warning; UI verification 16/16; limitations as documented in the SOP and the handoff.

Acceptance criteria: runs and transitions persist locally; the history screen works; technical and user-reported status are independent; failed/blocked/cancelled records can be reviewed; initialization is safe and repeatable; regression passes; documentation synchronized. Met on synthetic data; see the SOP's known limitations.

*Numbering note: the section below is the ORIGINAL plan's "Milestone 9 — Reliability and V1 acceptance" item, now numbered Milestone 11. (Historical: it was unbuilt and not authorized when this note was written; it has since been authorized, implemented and accepted.)*

### Milestone 11 — Reliability and V1 acceptance (AUTHORIZED 2026-11-11; IMPLEMENTED 2026-11-12; ACCEPTED by the user 2026-11-12)

Dependencies: Milestones 1–10 complete and accepted (satisfied 2026-11-11); explicit user authorization (given 2026-11-11). Amendment recorded in `BLAST.md` §15. Validation only: no feature, framework, provider or architectural change.

- [x] M11.1 Full test-suite validation: baseline 460 passed, 1 known warning (360.65 s); `compileall` exit 0; no skipped, xfail or environment-dependent tests (every browser test uses local synthetic pages); the one slow test (`test_a_worker_timeout_after_the_claim…`, ~32 s) is deliberate, not flaky. Final regression after the corrections: **478 passed, 1 warning in 451.94s**, exit 0 (details in `progress.md`).
- [x] M11.2 Browser and workflow reliability: `tests/test_reliability.py` (18 tests) covers a window closed by the user at three stages, a busy browser never closed by a probe, shutdown failure, navigation timeout, worker timeouts during verification and filling, network failure at start, a persisted `submission_unknown` across a restart (service and HTTP), a store failure after the click, duplicate cancel/report; a hard process kill leaves no Chromium (scripted check). **Defects corrected:** (1) `browser_open` reported a closed window as open → idle-time liveness probe, `browser_closed` reason, worker released, Milestone 9 refuses a dead page; (2) a persisted `submission_unknown` could not be reconciled after a restart and locked the application for ever → terminal rows are restored read-only for view/reconcile, history links to them, the Milestone 10 run moves `interrupted → submitted | not_submitted` on reconciliation only. Milestone 9 click/claim/evidence/never-retry and Milestone 10 technical-vs-report separation unchanged.
- [x] M11.3 Gates and handoffs: existing coverage (visible CAPTCHA, password, OTP, login, redirect, restricted fields, comboboxes, date-year) re-run; new cases for a wizard "Next" button, iframe fields, a custom ARIA control, an invisible reCAPTCHA reaching the final review, and a network failure. CAPTCHA/OTP never handled; credentials never typed; restricted fields never filled.
- [x] M11.4 Sensitive-data review: no logging anywhere in `app/`; no screenshots or files written by the app; database holds no values (0 rows in `data/`, schema reviewed); pages and error messages never echo candidate values (pydantic errors withheld); `.gitignore` covers profile, resumes, `data/`, `.tmp/`, `logs/`, `.env`, browser profile. Findings (no defect): `.tmp/` holds synthetic-data regression logs, UI drivers and four synthetic screenshots from earlier verifications; stale Playwright temp profiles in `%TEMP%` predate this project (Aug–Oct 2026); the documented 30-day/7-day retention process is not implemented because nothing exists for it to delete. Details in `findings.md`.
- [x] M11.5 Supervised end-to-end validation (2026-11-12, secondary Greenhouse test page, synthetic profile "Alex Example", temporary stores, headed Chromium, click hard-disabled, real routes and pages): 18/18 steps — live `POST /jobs` (first ever live run: 201, `partial`, title only), discovery (48 controls), mapping, review and approval (3 fields), preview, fill and read-back (3/3 verified), final review prepared (one "Submit application" control, 14 unresolved required fields listed), all three confirmation refusals (409), cancel releases the window, history, user report separate from technical state, timeline. **Nothing was submitted; no click was attempted.** Synthetic results and fixture results are recorded as such.
- [x] M11.6 Documentation: `README.md` rewritten (setup incl. database, profile and resume directory; normal operation; recovery table; limitations; data handling); SOPs updated (`application-execution`, `application-submission`, `application-tracking`, `application-lifecycle`, `browser-and-form-discovery`, `job-intelligence`, `system-overview`); `BLAST.md` §15 and §9/§4.1 ticks; `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`.
- [x] User acceptance of Milestone 11 and of V1 (2026-11-12). Accepted with 478 passed, 1 known warning; `compileall` exit 0; supervised end-to-end 18/18 with synthetic data and no actual Submit click; limitations and open items retained as documented in M11.4, M11.5, `findings.md`, `README.md` and the handoff. No real employer application has been submitted.

Acceptance criteria: V1 criteria pass and the user approves release. **Met and accepted by the user on 2026-11-12.** Documentation-only record; no code, tests, schema, dependencies or runtime behavior changed.

---

## V2 — Workday support (APPROVED 2026-11-22; see `BLAST.md` §16)

**Status 2026-11-25:** Milestones 12 and 13 are accepted. The user authorized
Milestone 14; implementation is verified and awaits user acceptance. M15–M17 are unstarted.

### Milestone 12 — Workday reconnaissance (read-only, supervised) — ACCEPTED 2026-11-23
- [x] M12.0 Supervised read-only recon tool `.tmp/workday_recon.py` (fresh non-persistent headed Chromium; opens one URL, then never clicks, types or navigates; per Enter records the accepted Milestone 5 discovery report plus Workday structural markers; no control values; dropdown/combobox captions and labels redacted; URL query stripped). Synthetic leak check passed (no planted value in output). No live run yet.
- [x] M12.1 With the user present, the user signs in on 1–2 real Workday employer sites in JobCopilot's headed window; JobCopilot only reads pages (no fill, no click).
  - Completed on one site, Mavenir (`R0016290-1`), 2026-11-22: the user manually continued from the application chooser and confirmed the fields were ready; read-only capture reached My Information, step 1 of 5. Credential entry/sign-in gates were not observed. Existing scanner: 14 supported / 4 ambiguous / 1 unsupported / 12 informational; no password inputs or iframes on this page. Two structure snapshots in `.tmp/workday_recon/mavenir-20261122-210143/`. A selected answer appeared in an accessibility instruction; removed from the capture and excluded by the corrected tool (synthetic privacy check passed). Browser left open; the existing process has the older tool loaded and must not take more snapshots. M12.2–M12.3 have not started.
- [x] M12.2 Record verified facts per wizard page: URL patterns, sign-in and gate behavior, control markup (`data-automation-id` or equivalent), required markers, how custom dropdowns, dates and file uploads appear. Synthetic, sanitized HTML fixtures saved for tests (no candidate values).
  - **ACCEPTED by the user 2026-11-23**, with documented gaps retained. Five fixtures (chooser + four wizard pages) and facts in `tests/fixtures/workday/README.md`; live structure captures from one Mavenir application. Review Back / Submit labels are user-confirmed only; no Review DOM/fixture. Sign-in/gates, open options, interactions, upload transitions and other gaps remain unverified. Acceptance does not establish Workday fill support.
- [x] M12.3 Write SOP `architecture/workday.md` from the observed facts; list what is unsupported.
  - **ACCEPTED by the user 2026-11-23, together with Milestone 12 overall.** Documentation-only SOP covers evidence/provenance, supervised procedure and privacy correction, page/control markers, required/label interpretation, unsupported behavior, current safety rules and later milestone boundaries. All documented evidence gaps remain. No new browser capture or application behavior. M13-M17 remain unauthorized and unstarted.
- Acceptance: facts, fixtures and SOP accepted by the user on 2026-11-23, with the recorded limitations retained; missing behavior is not verified by acceptance.

### Milestone 13 — Scan the current page + Workday detection (read-only, ACCEPTED 2026-11-23)
- [x] M13.1 Discovery trigger for the page already open in JobCopilot's window (no navigation); existing gates still block password/OTP/CAPTCHA/login pages. Separate plain-form screen `/discovery-browser`, one temporary headed browser, manual sign-in/navigation, explicit close and shutdown cleanup.
- [x] M13.2 Workday provider detection and Workday control discovery (labels, required, options) behind the adapter boundary; unverified controls stay `unsupported`. Associated question labels exclude selected captions/instructions; custom options remain unavailable without interaction; dates/search/upload controls remain unsupported.
- [x] Excluded hidden dropdown helpers and the selected-items display from the field list while retaining the controls themselves and authentication gates. After the correction, 93 focused discovery tests passed with 1 known warning in 39.74s. Compilation passed.
- [x] The implementation baseline passed 531 tests with 1 known warning in 437.74s and passed synthetic UI verification. The full suite predates the two follow-up corrections. The restarted server opened the public Workday posting, and the user reported seeing scanned fields. The helper correction was verified on fixtures and takes effect when the app restarts.
- [x] User accepted Milestone 13 on 2026-11-23. Custom dropdowns, dates, search widgets and uploads remain unsupported. Milestone 14 requires separate authorization.

### Milestone 14 — Workday mapping and per-page review (authorized 2026-11-25)
- [x] M14.1 Map My Information fields (name, email, phone, address) through the existing alias registry; new aliases only for verified Workday labels. City is supported; the 2026-11-26 user-authorized source enrichment adds address lines/postal-code mappings when explicit facts exist.
- [x] M14.2 Review and approval per captured supported wizard page, reusing Milestone 7 (one live review, snapshot digest, signed approval), with read-only live structure checks.
- [x] Current safety rules apply: credentials and enabled restricted categories produce no proposals.
  BLAST §17 supersedes the historical page/category exclusion: the category switch is
  dormant, so no blanket Voluntary Disclosures exclusion is introduced. Self-Identify
  remains unverified/manual; My Experience and Review summaries are outside this review flow.
  Address fields were schema gaps in the original M14 baseline; the user authorized
  optional address/postal fields on 2026-11-26. Missing address values, local names
  and phone extension still stay manual.
  Verification: 19 new local synthetic tests; full regression **556 passed, 1 known
  warning in 563.52s**; compilation exit 0; desktop/mobile synthetic UI checked.
  Implemented and verified, awaiting user acceptance; no new live Workday validation.

### Milestone 15 — Workday filling per page (never clicks Next or Submit)
- [x] M15.1 Fill approved text fields and verified Workday dropdown/date controls; read back every value; never overwrite.
- [x] M15.2 Static test: no Workday navigation, Save, Add or Submit click anywhere in the package.
  Implemented in `tests/test_workday_static_safety.py`: checks discovery, review
  and execution packages (including new modules), indirect attribute references
  and common scripted navigation/submission patterns. 17 focused checks passed.
  This is a static source guard, not proof against arbitrary dynamic code.
- [x] Resume upload only with separate confirmation, as in Milestone 8.

  **M15 implementation detail, 2026-11-26:** approved text/email/tel/url/textarea
  filling uses the existing browser after completed signed review and explicit
  fill confirmation. Existing values are preserved, the page is checked before
  writes, read-back runs immediately and in a final pass, and each review permits
  one attempt. Timeout/expiry checks also run immediately before writing.
  Latest focused fill/static checks: 32 passed, 1 known warning in 51.20s;
  compilation passed. No M15 full regression or live automated fill was performed.
  Live My Information and Phone Device Type open/closed menu structures were
  captured with the user navigating/selecting. Exact selection/read-back remains
  unverified because the old recorder redacts text. New read-only verification
  launcher is prepared and synthetic-checked; awaiting "new menu ready".
  Dropdown/date support and separately confirmed resume upload are not implemented.

### Milestone 16 — Multi-page run tracking and V2 reliability (completion confirmed 2026-11-29)
- [x] M16.1 One tracked application run spanning several page reviews and fills; history shows per-page progress; user reports the submission manually.

  The user confirmed completion with documented limitations retained.
  One supervised Mavenir run recorded reviews of My Information,
  My Experience, Application Questions and Voluntary Disclosures under one run.
  The approved My Information fill preserved seven existing values and recorded
  zero verified writes. Manual submission reporting, successful new writes, and
  a journey to Review have not been verified live. Completion confirmation
  authorized the full regression; its result is recorded in the current handoff.
  See `CHATGPT_HANDOFF.md` for exact evidence and limitations.

  Closure verification: full run 651 passed / 1 failed (SQLite module-placement
  guard); persistence relocated to `repository.py`, guard retained. Post-fix
  focused runs passed 12 and 51 tests; compilation passed. A second full-suite
  run was not performed. Completion confirmation retains the live evidence gaps.

### Milestone 17 — Saved answers for custom questions (user decision 2026-11-22: after Workday; fill without a click, check before Submit)
- [ ] M17.1 "Save for future applications" on manual and corrected answers in the review screen; written through `ProfileService` as `user_supplied` / `verified`; optional alternative wordings per saved answer.
- [ ] M17.2 Deterministic similar-question matching (normalized word overlap with a fixed threshold, no LLM); exact and similar matches of saved answers fill without an approval click; restricted questions never match; choice controls need an exact option.
- [ ] M17.3 Final-check page before the user submits (Greenhouse final review and Workday): every saved answer used, the form question vs the saved question, the answer, and exact/similar.
- [ ] Tests: similar wording matched, unrelated wording not matched, restricted wording never matched even when similar, nothing saved without the tick.

Deferred (separate approval later): repeatable work-experience / education sections; Milestone 9-style controlled submission on Workday.
