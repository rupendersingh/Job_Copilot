# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Authority and workflow

**Current 2026-11-26 M15 update (supersedes older status below):** user authorized
M15 and requested completing M15.2 and pending M15 items. Current-page approved
text filling is implemented and focused-tested; M15.2 is implemented with 17
passing static checks. Latest fill/static check: 32 passed, 1 known warning in
51.20s; compilation passed. No M15 full regression ran; 572 passed below predates
M15. Dropdowns, dates and separately confirmed resume upload remain pending.
M15 is not complete/accepted; M14 acceptance is not recorded; M16/M17 are unstarted.

Regression and status/handoff updates require user-confirmed milestone completion.
The explicit request "Update the documents" authorizes this interim update only.
Use `CHATGPT_HANDOFF.md` for the next live step: new verification browser awaiting
"new menu ready". Do not scan before readiness, reuse the old redacted recorder
as exact-value evidence, or repeatedly retry the failed native-window attachment.

**Latest 2026-11-26:** user authorized pending mappings from a supplied profile.
Optional address/postal fields, exact salary question mapping and a conservative
source enrichment are implemented. Private profile merge preserved existing data;
source untouched. Full regression: **572 passed, 1 known warning in 866.12s**;
compilation passed; offline private-profile checks produced 7 My Information and
2 Questions proposals, with no browser values written. No Workday widget/fill support was
added. M14 still awaits acceptance; M15–M17 remain unauthorized/unstarted.

**Latest 2026-11-25:** the user authorized Milestone 14. Current-page Workday
mapping and signed review are implemented and verified, awaiting user acceptance.
Full regression: 556 passed, 1 known warning in 563.52s; compilation and synthetic
desktop/mobile UI checks passed. No live Workday verification for M14.
See `architecture/workday.md` for supported steps and page binding. No Workday
filling or submission is available. M15–M17 are unstarted and unauthorized.

**Earlier 2026-11-23:** the user accepted Milestone 13. `/discovery-browser`
supports manual sign-in followed by read-only Workday discovery. The latest
helper correction passed 93 focused tests with 1 known warning. See the Workday
SOP for evidence and limits. Milestone 14 requires separate authorization.

**Earlier 2026-11-23:** M12.2, M12.3 and Milestone 12 overall accepted by the user
with documented gaps retained; the SOP is `architecture/workday.md`.
This acceptance record is documentation only. M13–M17 remain
unauthorized. Use the SOP and `tests/fixtures/workday/README.md` for current
evidence/unsupported boundaries. Older milestone status text below is historical.

`BLAST.md` is the project constitution and takes precedence over this file. If anything here conflicts with it, follow `BLAST.md`. Before making changes, read `BLAST.md`, `task_plan.md`, `findings.md`, and the latest entries in `progress.md`.

- Work on **one user-authorized task at a time**. Never advance to the next milestone on your own. Current status: Milestones 1–7 are complete and accepted (Milestone 5 with documented limitations). Milestone 7 (human review and mapping approval; review only, no filling) was implemented on 2026-11-09 and ACCEPTED by the user on 2026-11-10 (UI verification 61/61; regression 289 passed, 1 warning). Jinja2 plain forms are retained; no HTMX in V1 without separate approval. **Milestone 8 (Application Form Filling; approved fields only, never submits) was authorized by the user and implemented on 2026-11-10; it awaits user acceptance and has had no live Greenhouse run (full regression 364 passed, 1 warning).** *Update 2026-11-10: the user ACCEPTED Milestone 8 and authorized Milestone 9.* **Milestone 9 (Controlled Application Submission; one native submit click after explicit per-application confirmation) was implemented on 2026-11-10 and was **ACCEPTED by the user on 2026-11-11** (full regression 431 passed, 1 warning after the 2026-11-10 review corrections; headed UI verification 25/25; supervised non-submitting live check done; no real application submitted).** Milestones 1-9 are accepted. **Milestone 10 (Application Tracking) was implemented on 2026-11-11 and ACCEPTED by the user the same day (29 new tests; full regression 460 passed, 1 warning).** **Milestone 11 (Reliability and V1 Acceptance) was authorized by the user on 2026-11-11 and implemented on 2026-11-12: validation only, two reliability corrections (closed-window detection in `app/application_execution/`; restart-safe reconciliation of a persisted `submission_unknown` in `app/application_submission/` with the matching `interrupted -> submitted | not_submitted` transition in `app/application_tracking/`), `tests/test_reliability.py` (18 tests), a supervised live end-to-end validation with synthetic data and no submission, and the README/SOP documentation. It awaits the user's acceptance of V1 (final full regression 478 passed, 1 warning).** No later milestone exists in the V1 plan; anything beyond needs separate explicit authorization. *Update 2026-11-22: V1 is ACCEPTED (2026-11-12). V2 Workday support (`BLAST.md` §16, `task_plan.md` Milestones 12-17) was APPROVED by the user on 2026-11-22 and **Milestone 12 (supervised read-only reconnaissance) is authorized and in progress**; Milestones 13-17 are not authorized. No Workday code exists in `app/`; the recon tool is `.tmp/workday_recon.py` (run by the user, never clicks or types). The restricted-QUESTION list is switched off (`RESTRICTED_QUESTIONS_ENABLED = False`, BLAST.md §17); the credential rule stays on.*
- Before significant edits, state the intended change and the files you expect to touch.
- After each task, update `progress.md` with a dated entry: files changed, exact commands run, and exact test results. Update `findings.md` for new verified discoveries or decisions, `task_plan.md` for checklist status, and the relevant `architecture/*.md` SOP when behavior changes. Code and SOPs must not drift apart. `CHATGPT_HANDOFF.md` mirrors the current status for handoff and should stay consistent with it.
- End each task with the completion report defined in BLAST.md §11: Task, Changes, Verification, Limitations, Plan impact, Next task.
- Do not add frameworks, dependencies, ATS providers, or infrastructure without approval. The approved stack is Python 3.11, FastAPI, Jinja2 plain HTML forms (HTMX is not used and needs separate approval; no React or other frontend framework), Playwright/Chromium, Pydantic v2, SQLite, and PyYAML. LLM integration is deferred.
- This checkout is not a git repository, so `git status` and `git check-ignore` do not work here.

## Commands (PowerShell, Windows)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium

.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload     # http://127.0.0.1:8000/health

.\.venv\Scripts\python.exe -m pytest -q                          # full suite
.\.venv\Scripts\python.exe -m pytest -vv --durations=10          # verbose full suite (used for recorded verification)
.\.venv\Scripts\python.exe -m pytest tests/test_candidate_profile.py
.\.venv\Scripts\python.exe -m pytest tests/test_job_intelligence.py::test_parser_extracts_all_approved_job_fields
.\.venv\Scripts\python.exe -m compileall -q app
.\.venv\Scripts\python.exe -m app.form_discovery "<greenhouse URL>" --headed   # read-only discovery, prints JSON
```

The test suite always shows one Starlette TestClient deprecation warning. It is expected and does not block anything. External network access has varied: Playwright was denied (`net::ERR_NETWORK_ACCESS_DENIED`) through 2026-11-08 but reached Greenhouse on 2026-11-09. Tests therefore never depend on the network; browser tests use local `data:` pages and parser tests use HTML fixtures. Do not claim a live result unless you actually observed it, and live discovery runs need user supervision.

Playwright's sync API allows only one running instance per thread. `tests/test_form_discovery.py` shares one module-scoped `BrowserSession`, so any test that starts its own session belongs in a separate module (see `tests/test_form_discovery_service.py`).

## Architecture

This is a local-first modular monolith built on the A.N.T. layering from BLAST.md §6:

- **Architecture**: `architecture/*.md` holds the SOPs and data contracts. Each workflow gets an SOP before it is implemented.
- **Navigation**: orchestration lives in FastAPI and application services. Right now that is just `app/main.py`. This layer must not contain ATS selectors or browser interaction code.
- **Tools**: small, typed, deterministic modules under `app/`.

Implemented packages:

- `app/browser/browser_session.py`: `BrowserSession` is a context manager. Each use launches a fresh, non-persistent Chromium context, and it raises `BrowserLaunchError`, `BrowserNavigationError`, or `BrowserShutdownError` on failure. Browser state is never persisted. All ATS selectors and browser behavior belong behind this browser/adapter boundary.
- `app/job_intelligence/`: data flows `POST /jobs` → `JobPageReader` (reads rendered HTML through `BrowserSession`, without keeping it) → `JobParser` (deterministic semantic-HTML extraction, no LLM, records missing or ambiguous fields in `extraction_issues`) → `JobRepository` (SQLite at `data/jobcopilot.sqlite3`, normalized records only, never raw HTML). `GET /jobs/{job_id}` retrieves a saved record.
- `app/candidate_profile/`: `models.py` holds the versioned Pydantic schema, which rejects unknown keys. `service.py` provides `ProfileService.load/save/update`, which validates first, deep-merges updates, and writes atomically. Reusable answers carry provenance. An `ai_generated` answer must stay `unverified` until it is changed to `user_verified`.

- `app/form_discovery/` (Milestone 5) is **read-only and transient**:
  - `dom_scan.py` runs one `page.evaluate` through `BrowserSession.inspect_page` and never reads control values. Before it, a passive wait of at most 2 seconds (`PRE_SCAN_WAIT_MS`) lets late widgets and CAPTCHA indicators render. Tests pass `wait_ms=0` for static fixtures.
  - Credential-like fields (label, name, or id containing password, passcode, or passphrase) are `sensitive` with status `restricted`; they are never mapped or filled.
  - `builder.py` is pure Python. It checks gates first (visible CAPTCHA, password, OTP, login path, redirect produce `blocked` with no fields), then labels, required state, grouping, and statuses.
  - `service.py` holds a one-at-a-time lock and turns browser errors into `failed` reports.
  - Results are never stored (user decision): no SQLite, no files, no screenshots.
  - Triggers are `POST /form-discoveries` and the CLI. The contract is in `architecture/data-contracts.md`.

- `app/field_mapping/` (Milestone 6) is **pure, transient, and proposal-only** (SOP: `architecture/field-mapping.md`):
  - `map_fields(DiscoveryReport, CandidateProfile) -> MappingReport` gives every discovered field one status. Order: informational, restricted, unsupported, missing label, discovery-ambiguous, duplicate label, schema gap (preferred name only; first/last name map to `personal_information.first_name`/`last_name` since 2026-11-17, never split from `full_name`), alias registry, verified reusable answer, else unmapped.
  - `aliases.py` is the only route from a label to a profile path (exact normalized equality; validated at import). `safety_rules.py` is the restricted registry (credentials, work authorization, sponsorship, citizenship, demographics, disability, veteran, EEO); it wins over control type, aliases, and profile facts. `application_preferences.work_authorization` and `requires_sponsorship` are never mapping sources.
  - `service.py` loads the profile through `ProfileService`, withholds profile error details (pydantic errors echo values), and keeps no state. No browser, SQLite, file writes, or logging; a static test enforces this. Trigger: `POST /field-mappings` (no GET).
  - `MappingReport` model validators make a blank proposal or a matched-but-restricted result impossible. No approval or fill action exists yet.

- `app/mapping_review/` (Milestone 7) is **transient, review-only, and never touches a browser** (SOP: `architecture/review-and-approval.md`):
  - `MappingReviewService` keeps at most one live review in memory (60-minute TTL, wiped on expiry or invalidation, lost on restart). It runs the Milestone 6 mapper itself; clients send only a discovery report and decisions (`approve | reject | correct | manual | reopen`), never a status or approval flag.
  - Only `matched` results are eligible. Restricted, unsupported, informational, manual, and unmapped fields accept no decision; eligibility is re-checked on every request.
  - Corrections are validated per control, labelled `user_provided_for_this_application`, and never written to the profile.
  - `digest.py` builds the snapshot digest (discovery id, profile fingerprint, mapping-rules version, per-field digests). Every request re-maps against the current profile and rules and invalidates the review on any difference.
  - `complete` issues an `ApprovalArtifact` signed with HMAC-SHA256 using a per-process random key (a restart invalidates all approvals). `verify` checks signature, review, expiry, and freshness.
  - `routes.py` serves JSON and server-rendered Jinja2 pages (`/reviews/new`, `/reviews/{id}`, ...); templates in `app/templates/mapping_review/`, CSS in `app/static/`. No SQLite, files, logging, or profile writes; a static test enforces this. HTMX is not vendored yet; the pages are plain forms.

- `app/application_execution/` (Milestone 8) is **transient, human-confirmed and never submits** (SOP: `architecture/application-execution.md`):
  - `approval_gate.py` verifies the artifact through `MappingReviewService` (`verify` plus the read accessor `approved_discovery`); `page_verifier.py` compares a fresh live discovery with the reviewed snapshot by canonical structural fingerprint and aborts on any material mismatch; `locator_resolver.py` resolves exactly one visible, enabled live control from its id or name; `fill_planner.py` is pure; `fill_executor.py` is the only module that changes a control (`fill`, `select_option`, `check`, `set_input_files`); `readback_verifier.py` reads state back; `browser_worker.py` is the one thread that owns the browser (Playwright sync is thread-bound); `service.py` is the explicit state machine, one operation at a time.
  - Nothing changes on the page before `confirm_fill`; a resume uploads only with a separate `confirm_upload`. Pre-existing values are never overwritten; restricted and unsupported fields are never touched. Views contain no candidate values or file paths. A static test forbids click, key presses, script evaluation, submit, SQLite, logging and file writes in the package.
  - Routes: `GET /executions/new`, `POST /executions`, `GET /executions/{id}`, `POST /executions/{id}/confirm`, `POST /executions/{id}/cancel`. The real app launches a headed browser and leaves the window open for the user to inspect and submit; `tests/test_application_execution.py` serves synthetic pages through Playwright routing (do not simulate redirects with 3xx; they bypass routing and reach the real network).

- `app/application_submission/` (Milestone 9) is **explicitly confirmed, one-shot, and the only place that clicks** (SOP: `architecture/application-submission.md`):
  - Input is a `completed` Milestone 8 execution whose browser is still open (`ApplicationExecutionService.handoff`). `inspection.py` re-checks everything live (approval, gates, identity, structure, fingerprint, read-back of every filled value, unresolved required fields, one submit control); nothing from Milestone 8 is trusted by itself and nothing is repaired. Since 2026-11-17 the only structural tolerance is a reviewed file field that JobCopilot did not upload to (not sensitive or restricted) and that the portal removed after the user attached a file: `compare_structure(..., tolerate_removed_files=True, operated_ids=...)`, attested as `file_attached_by_you`. Milestone 8 never passes that flag.
  - `service.py` is the state machine (`preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting -> submitted | submission_unknown`, plus `blocked`, `failed_before_submission`, `cancelled`, `not_submitted`). `confirm` needs three explicit flags, the preview's binding digest and an attestation per unresolved required field; GET never inspects or submits.
  - `submit_executor.py` holds the single `.click(` of the package; `outcome_verifier.py` requires positive portal evidence; an uncertain result is `submission_unknown` and is never retried (the user reconciles).
  - `repository.py` persists outcome rows only (table `application_submissions`, no form values) and enforces one locked row per application with a partial UNIQUE index and an atomic claim committed before the click. The table is created and restart recovery runs only in the FastAPI lifespan (`SubmissionRepository.initialize()`), never at import; tests call `initialize()` explicitly.
  - Routes: `GET /submissions/new`, `POST /submissions`, `GET /submissions/{id}`, `POST /submissions/{id}/confirm|cancel|reconcile`. Tests use a local receiver (`SubmitSite`) that counts POSTs; never test against a real employer.

- `app/application_tracking/` (Milestone 10) is **persisted, observe-only, and never drives a workflow** (SOP: `architecture/application-tracking.md`):
  - `repository.py` owns tables `application_runs` and `application_run_events` (foreign key on, CHECK-constrained states, atomic transition + event, idempotent `initialize()` called only from the FastAPI lifespan after the submission repository; restart recovery marks in-flight runs `interrupted`). It is the only module in the package that imports `sqlite3`.
  - `service.py` exposes hook methods (`execution_started`, `execution_state`, `submission_started`, `submission_state`) that the Milestone 8 and 9 services call through their optional `tracker` argument (a callable returning the service). Hooks never raise into the workflow; failures are kept as `last_error` and shown on the history page. One run per execution; the Milestone 9 row is read by `submission_id` at view time and never copied.
  - Technical state (workflow state plus the Milestone 9 row) and the user's report (`not_reported | reported_submitted | reported_not_submitted`, note, time) are separate columns; neither is ever inferred from the other.
  - Routes: `GET /applications`, `GET /applications/{run_id}`, `POST /applications/{run_id}/report`; templates in `app/templates/application_tracking/`. No retries, restarts or resubmission exist.

Milestone 11 additions: `BrowserWorker.probe` (idle-only read-only check) and `ApplicationExecutionService._page_alive` (a closed window releases the worker; reason `browser_closed`); `ApplicationSubmissionService._restore` (terminal rows viewable and, when unknown, reconcilable after a restart; nothing in flight is resumed); `tests/test_reliability.py` holds the closed-window, timeout, shutdown, network-failure, restart-reconciliation, wizard, iframe, custom-control and invisible-CAPTCHA cases. Reliability scripts that kill processes or touch the live page live in `.tmp/` and are not tests.

Testing pattern: API tests swap the module-level singletons in `app.main` (`job_page_reader`, `job_repository`, `form_discovery_service`, `mapping_review_service`, `application_execution_service`, `application_submission_service`, `application_tracking_service`, and the repositories `submission_repository` / `tracking_repository` for lifespan tests) using `monkeypatch.setattr`, back them with `tmp_path` SQLite files, and call the app through `fastapi.testclient.TestClient`.

## Non-negotiable invariants (BLAST.md §10)

- Never invent candidate facts. Unknown, ambiguous, or missing values stay visible, and the system fails closed.
- Fill only values the human has approved. Never submit an application automatically. *Amended 2026-11-10 (BLAST.md §13): submission happens only through the Milestone 9 controlled action, once, after the user's explicit confirmation of that exact application; never retry it, and never perform a real submission just to demonstrate the feature.*
- Run one application at a time.
- On CAPTCHA, OTP, login, account creation, a password field, an unsupported control, or an uncertain browser state, stop and hand off to the user. Never bypass or retry these.
- Never persist cookies, passwords, OTPs, sessions, or browser profiles.
- Keep private data out of version control: `candidate_data/profile.yaml`, `candidate_data/resumes/`, `data/`, `.tmp/`, `logs/`, and `.env`. Only the placeholder `candidate_data/profile.example.yaml` belongs in the repo. Use `.tmp/` for intermediate files.
