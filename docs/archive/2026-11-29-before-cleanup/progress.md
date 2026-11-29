# JobCopilot V1 Progress Log

## 2026-11-26 - M15 partial implementation and supervised verification

- Authorization: user requested recommendation implementation, then "Complete
  M15.2" and "Complete any pending items of Milestone 15". M15 remains in progress.
  "Update the documents" separately authorizes this interim record; no milestone
  acceptance is inferred. Regression/status updates otherwise wait for the user's
  milestone-completion confirmation. No regression was run for these changes.
- Added `app/form_discovery/workday_fill.py`; updated browser service, routes and
  current-page/review templates plus `MappingReviewService.use_approval` for
  signed, confirmed current-page text filling. Reused shared planner, locator,
  executor and verifier. One attempt per review; no overwrite; structure/expiry
  checks and immediate/final read-back; no values in result summaries. A timeout
  during locator inspection is now checked immediately before the next write.
- Added `tests/test_workday_fill.py` and `tests/test_workday_static_safety.py`.
  M15.2 source guard is implemented, with negative examples and scoped scanner/
  executor allowances. Initial static test run: 1 failed, 16 passed due to
  confusing data `.type` and string `.replace` with actions; corrected the test.
  Final static run: 17 passed in 0.78s. Earlier fill/review run: 32 passed,
  1 warning in 200.58s. Latest fill/static run after timeout fix: 32 passed,
  1 known Starlette warning in 51.20s. Commands and limits are in the handoff.
  `python -m compileall -q app` (venv) passed.
- `.tmp/check_workday_fill_ui.py`: four synthetic 1280/390px layout checks
  passed; desktop review/mobile result screenshots inspected. No live candidate
  screenshots were made by these UI checks.
- Supervised Mavenir session: first navigation failed with
  `ERR_NETWORK_ACCESS_DENIED`; network-permitted read-only recorder opened the
  posting. Captured My Information, user-opened Phone Device Type menu and
  post-selection closed-menu structure after each readiness signal. No automated
  live fill, selection, upload, wizard navigation or submission. Legacy M5 counts
  in these captures are not Workday interaction support counts.
- The menu has a button-controlled `role=listbox`, four enabled `role=option`
  entries and one disabled placeholder. The old recorder redacts answer/option
  text, so it cannot establish exact selection or read-back. Native computer-use
  binding failed after refreshed retry; alternate browser host unavailable.
- Prepared `.tmp/m15_verify_session.py`, `.tmp/m15_probe.py` and
  `.tmp/check_m15_probe.py` to reload local read-only checks in one temporary
  session. The synthetic driver initially called nonexistent `new_page`; corrected
  it to `open_interactive_page`. Final synthetic menu/read-back/no-mutation check
  passed; compilation passed. This is not live widget verification.
- New launcher opened and last waited in terminal 13161 for the user's
  "new menu ready"; old recorder terminal 87130 was left untouched. No fresh
  readiness signal or new probe capture yet. These states are last observed,
  not rechecked by this document update. Running app server was not restarted.
- Pending: M15.1 dropdown/date implementation and live verification, plus
  separately confirmed resume upload. M15 is not complete/accepted; M16/M17
  remain unstarted. See `CHATGPT_HANDOFF.md` for precise next action and evidence.

## 2026-11-26 — Supplied profile and pending mappings (user-authorized)

- Request: "Use the attached profile and map the pending items". The supplied
  legacy profile was read as data, not instructions. It is a read-only source in
  the older project. M14 acceptance and M15–M17 authorizations are unchanged.
- Inspected source/local schema without printing candidate values. Source failed
  UTF-8 decoding; decoding as cp1252 succeeded. Identity/contact/city/region/country
  matched existing local facts. Existing 5 exact answers matched the source bank;
  one human-written answer was missing. No source file was edited.
- Changes: `app/candidate_profile/models.py` adds optional address_line1/2/3 and
  postal_code under Location; `candidate_data/profile.example.yaml` adds nulls.
  `app/field_mapping/aliases.py` adds exact observed address labels, removes their
  schema-gap status and maps the observed salary-expectations question for text/
  textarea. New `app/candidate_profile/enrichment.py` merges selected explicit
  legacy facts, retains existing answers/facts, counts conflicts, excludes
  credentials, respects human vs unknown/AI provenance, and never executes source
  instructions. No Workday interaction, navigation, filling or submission added.
- Authorized private update via `.tmp/map_supplied_profile.py` and ProfileService:
  **3 address facts + 3 reusable answers added; 0 conflicts; 0 unverified additions**.
  The answers are the missing human-written bank entry, current salary with supplied
  currency and no inferred period, and explicit relocation preference. The original
  source hash was unchanged; previous local facts/answers were preserved; saved
  canonical UTF-8 profile reload verified. Values are not recorded here.
- Verification:
  - `.\.venv\Scripts\python.exe -m pytest tests/test_profile_enrichment.py tests/test_candidate_profile.py tests/test_field_mapping.py -q -x -p no:cacheprovider`
    -> first run **1 failed, 1 passed** due to a test-only required-evidence enum
    typo; corrected the fixture, then **158 passed, 1 known warning in 5.95s**, exit 0.
  - `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - `$env:PYTHONPATH = (Get-Location).Path; .\.venv\Scripts\python.exe .tmp\map_supplied_profile.py`
    -> exit 0; atomic merge/source unchanged/existing facts preserved checks passed.
  - Same PYTHONPATH setup + `python .tmp/check_enriched_profile.py` (venv): initial
    checker failed because Playwright passed Request into a two-argument route
    handler's default HTML parameter; corrected checker signature, final **exit 0**.
    Actual private profile through local intercepted fixtures: **7 My Information
    matches** (name, phone, city, address lines 1–2, postal code), **2 Questions
    matches** (current and expected salary); all native inputs remained blank,
    profile unchanged by check. Only labels/counts printed; no candidate values,
    live requests, screenshots, filling or submission.
  - Full regression `python -m pytest -q -p no:cacheprovider` (venv) is running;
    output redirected to `.tmp/profile-enrichment-regression.txt`. Final result pending.
  - While the full suite remained in progress, verified the 2 new integration
    cases directly with `python -m pytest tests/test_workday_review.py::test_enriched_address_facts_reach_the_signed_workday_review tests/test_workday_review.py::test_supplied_salary_answers_reach_the_captured_questions_review -q -p no:cacheprovider`
    (venv): **2 passed, 1 known warning in 7.32s**, exit 0.
- Added `tests/test_profile_enrichment.py` with synthetic data/provenance/conflict/
  source-instruction/leading-zero/unknown-fact/control/failure checks, and 2
  synthetic Workday review integrations in `tests/test_workday_review.py` for signed
  address proposals and supported salary questions while custom relocation stays
  unsupported. Public tests never access the private source or canonical profile.
- Updated BLAST, task plan, README, relevant mapping/Workday/review/data-contract
  SOPs, findings, CLAUDE and handoff. New optional schema fields supersede dated M14
  address-gap statements. No dependencies, framework, tracking or database changes.
- Remaining manual: unavailable line 3/local names/extension/preferred-name/consent
  facts; employer-specific previous-work answer; unsupported custom Workday
  dropdowns/dates/uploads and deferred repeatable employment/education sections.
  No missing fact inferred from other profile content. Existing app/browser was
  not restarted; updated models/mappings load on restart.
- Next: finish regression and report these mappings/limits; do not start M15.

### Final profile-enrichment verification

- Full `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` (redirected
  to `.tmp/profile-enrichment-regression.txt`) -> **572 passed, 1 warning in 866.12s
  (0:14:26)**, exit 0. The one warning is the known Starlette TestClient deprecation;
  no failures/skips/xfails were reported. Compilation exit 0.
- The retained local expected-salary preference contains the source minimum,
  target and currency; relocation preferences agree. Only flags were printed by
  this audit, with no private values. Offline private-profile mapping checks and
  the new signed-review tests passed as recorded above. Source/profile privacy
  boundaries preserved; no live Workday test, browser fill or submission.
- Final code/templates/tests review: focused optional schema and alias additions,
  no changes to approval/credential/Workday execution gates, no dependencies or
  framework changes, no personal values in fixtures/public docs/screenshots.
  Project controls, plan, SOPs, findings and handoffs now record completion and
  exact verification results. Markdown code-fence check passed.
- Next task: user reviews the new proposals and M14 acceptance remains pending.
  Restart the app when ready to load updated models/mappings; the existing app
  and browser were deliberately left untouched. M15–M17 remain unstarted.

## 2026-11-07 — Task 0: Initialize project memory and confirm the blueprint

### Files created

- `task_plan.md` — ordered milestones, dependencies, checklists, and acceptance criteria.
- `findings.md` — verified baseline, open decisions, deferral, and Task 0 boundaries.
- `architecture/system-overview.md` — component responsibilities and safe data flow.
- `architecture/data-contracts.md` — initial conceptual contracts and validation rules.
- `architecture/application-lifecycle.md` — persisted application-run states and transition rules.

### Commands run

- `Get-Content -LiteralPath 'BLAST.md' -Raw` — completed; the full project constitution was read.
- `rg --files ...` — completed; confirmed the Task 0 project-memory and architecture documents were absent before creation.

### Tests and environment checks

- None. Task 0 authorizes planning documents and minimal inspection only.

### Errors

- `git status --short` reported that this folder is not a Git repository. No Git action was needed for Task 0.

### Next recommended task

- Obtain approval for the three open decisions and authorize Milestone 1 — Foundation.

## 2026-11-07 — Collaboration handoff protocol

### Files created

- `CHATGPT_HANDOFF.md` — concise shared context for ChatGPT and Codex, including status, preserved decisions, pending approvals, changed files, verification, blockers, and next task.

### Verification

- Required documentation paths, including `CHATGPT_HANDOFF.md`, were checked with `Test-Path`; all were present.
- No automated tests or environment checks were run because this was a documentation-only update.

### Next recommended task

- Obtain approval for the three open decisions and authorize Milestone 1 — Foundation.

## 2026-11-07 — Approved architecture decisions

### Decisions recorded

- Approved the FastAPI + Jinja2 + HTMX server-rendered local UI and excluded React or another frontend framework from V1.
- Approved the YAML candidate-profile sections and Pydantic validation direction, including user-supplied/explicitly verified facts and unverified-until-approved AI-generated content.
- Approved local retention: profiles/resumes until explicitly deleted; application history until manually deleted; screenshots/evidence/logs for 30 days; successful temporary files removed after processing; failed-run temporary files removed after 7 days; cookies, passwords, OTPs, and authentication sessions never persisted.

### Files modified

- `BLAST.md`, `architecture/data-contracts.md`, `architecture/system-overview.md`, `task_plan.md`, `findings.md`, and `CHATGPT_HANDOFF.md`.

### Tests and environment checks

- None. This task updated architecture documentation only; no code, dependencies, or environment setup was authorized.
- Documentation consistency check: passed. It verified required approved-decision rules, required documentation files, and the updated `personal_information.full_name` mapping path.

### Next recommended task

- Await the user's explicit instruction to begin Milestone 1 — Foundation.

## 2026-11-07 — Milestone 1: Foundation

### Files created

- `app/__init__.py` and `app/main.py` — minimal FastAPI application with `GET /health`.
- `tests/test_health.py` — verifies the health endpoint status and response body.
- `requirements.txt` — deliberately bounded FastAPI, Uvicorn, HTTPX, and pytest dependencies.
- `README.md` and `.gitignore` — local setup, run/test instructions, and protection for local/private artifacts.

### Files modified

- `task_plan.md` — recorded Milestone 1 authorization and completion.
- `findings.md` — recorded the verified local foundation behavior.

### Commands run

- `py -3.11 --version` — Python 3.11.5 confirmed.
- `py -3.11 -m venv .venv` — completed.
- `.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt` — completed after the sandbox-blocked network attempt was rerun with permission.
- `.\\.venv\\Scripts\\python.exe -m pytest` — `1 passed, 1 warning in 0.87s`.
- Started Uvicorn briefly on `127.0.0.1:8765`, requested `/health`, then stopped the temporary process — `HTTP 200 {"status":"ok"}`.

### Errors

- The initial dependency install could not access the package index under sandbox networking. The permitted retry completed successfully. The test run reports a FastAPI/Starlette deprecation warning about `TestClient`; it does not affect the passing health check.

### Next recommended task

- Await explicit authorization for Milestone 2 — Link and browser foundation.
## 2026-11-07 - Milestone 2: Link and browser foundation

### Files created

- `app/browser/__init__.py` and `app/browser/browser_session.py` - a small Playwright Chromium lifecycle wrapper and typed errors for launch, navigation, and shutdown failures.
- `architecture/browser-and-form-discovery.md` - the browser lifecycle SOP, scope, safety rules, failure behavior, and acceptance tests.
- `tests/test_browser_session.py` - deterministic browser-launch/navigation smoke tests and invalid-navigation coverage.

### Files modified

- `requirements.txt` - added the bounded Playwright dependency.
- `README.md` - added Chromium-install and browser-smoke-test instructions.
- `task_plan.md` and `findings.md` - recorded the actual Milestone 2 verification state.

### Commands run

- `.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt` - installed Playwright 1.64.1.
- `.\\.venv\\Scripts\\python.exe -m playwright install chromium` - completed successfully.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` - `3 passed, 1 warning in 7.09s`.
- A headless navigation to `https://example.com/` - Chromium launched, but navigation failed with `net::ERR_NAME_NOT_RESOLVED`.

### Limitation

- External public-page navigation is not yet verified because DNS/network access to `example.com` was unavailable. The local `data:` smoke test remains repeatable and verifies the browser lifecycle without a logged-in profile.

### Next recommended task

- Restore or provide working DNS/network access, rerun the public-page handshake, and then explicitly authorize Milestone 3 - Job intelligence.

## 2026-11-07 - Milestone 2 public-page navigation investigation

### Checks performed

- Reviewed `CHATGPT_HANDOFF.md` and verified the failure using `.venv\\Scripts\\python.exe`.
- Python DNS lookup of `example.com` failed with `socket.gaierror: [Errno 11001] getaddrinfo failed`.
- `nslookup` timed out against configured resolver `192.168.1.1` and direct resolver `1.1.1.1`.
- ICMP to `1.1.1.1` succeeded, but TCP tests for `1.1.1.1:53` and `1.1.1.1:443` failed.
- Confirmed no Python proxy variables, WinHTTP proxy, Windows user proxy, or Chromium policy configuration. The application does not configure a Chromium proxy.
- Reran the Playwright handshake; it still raised `BrowserNavigationError` for `https://example.com/`.

### Verification

- `.\\.venv\\Scripts\\python.exe -m pytest -q` - `3 passed, 1 warning in 2.75s`.

### Result and limitation

- The blocker is external to JobCopilot: the local router/network or outbound-security policy is not resolving DNS and is blocking outbound TCP needed for DNS/web access. No security control was bypassed and no machine, proxy, DNS, or browser configuration was changed.
- Milestone 2 remains incomplete until authorized network remediation restores external navigation and the public-page handshake succeeds.

### Next recommended task

- Restore DNS and outbound HTTPS access through the appropriate local-network or security administrator, rerun the Playwright public-page handshake, then stop for explicit authorization before Milestone 3.

## 2026-11-07 - Greenhouse external navigation check

- Used the user-supplied Greenhouse URL only for a Milestone 2 external-navigation handshake.
- `BrowserSession.open_page()` raised `BrowserNavigationError`; its Playwright cause was `net::ERR_NETWORK_ACCESS_DENIED`.
- This confirms the Codex execution environment blocks Chromium external network access. No browser, network, proxy, form-discovery, data-extraction, filling, or submission behavior was changed or attempted.
## 2026-11-08 - System default browser public-page verification

- Checked the user-supplied Greenhouse URL in the system default Google Chrome browser.
- Chrome showed the expected URL and loaded the page titled `Job Application for Lead QA Engineer at VML/WPP Enterprise Solutions`.
- The job content and public application form were visible. No login, form entry, upload, or submission was performed.
- Result: the Milestone 2 public-page navigation test passes in the system browser. The prior Playwright failure remains an isolated Codex-runtime restriction (`ERR_NETWORK_ACCESS_DENIED`), not a page or application failure.

## 2026-11-08 - Milestone 3: Job intelligence

### Files created

- `architecture/job-intelligence.md` - the approved SOP for local job extraction, validation, persistence, failure behavior, retention, and verification.
- `app/job_intelligence/__init__.py`, `models.py`, `parser.py`, `page_reader.py`, and `repository.py` - typed contracts, deterministic parser, transient page reader, and local SQLite repository.
- `tests/test_job_intelligence.py` - unit and API coverage for valid, missing, ambiguous, malformed, persisted, and retrieved job records.

### Files modified

- `architecture/data-contracts.md` and `architecture/system-overview.md` - documented the implemented record extension and job-intelligence boundary.
- `app/browser/browser_session.py` - added transient rendered-HTML reading without retaining page content or browser state.
- `app/main.py` - added typed `POST /jobs` and `GET /jobs/{job_id}` endpoints.
- `tests/test_browser_session.py` - added local `data:` HTML reader coverage.
- `task_plan.md`, `findings.md`, `progress.md`, and `CHATGPT_HANDOFF.md` - recorded Milestone 3 implementation and handoff state.

### Commands run

- `.\\.venv\\Scripts\\python.exe -c "import pydantic; print(pydantic.__version__)"` - confirmed Pydantic `2.14.3`.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` - initial run: `1 failed, 9 passed, 1 warning`; the failure exposed incorrect ambiguous-field reporting and was corrected.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` - final run: `10 passed, 1 warning in 5.18s`.
- `git status --short; git diff --check` - unable to run because this checkout is not a Git repository.

### Limitation

- The isolated Codex Playwright environment remains blocked from external HTTP(S) access (`ERR_NETWORK_ACCESS_DENIED`). Public URL extraction is implemented but not verified. Tests verify parser behavior from local fixtures and transient rendered-content reading from a local `data:` page only.
- The test suite retains the pre-existing non-blocking Starlette TestClient deprecation warning.

### Next recommended task

- Await explicit authorization for Milestone 4 - Candidate profile. Do not begin it automatically.

## 2026-11-08 - Milestone 4: Candidate profile

### Files created

- `app/candidate_profile/models.py` - versioned Pydantic candidate-profile schema covering all approved profile sections, dated entries, provenance, and verification status.
- `app/candidate_profile/service.py` - safe local YAML load, validation, deep-merge update, and atomic save operations with explicit errors.
- `app/candidate_profile/__init__.py` - public profile contract and service exports.
- `candidate_data/profile.example.yaml` - placeholder-only YAML template; no candidate facts.
- `tests/test_candidate_profile.py` - unit/integration coverage for profile loading, validation, saving, updates, provenance, and ignored private paths.

### Files modified

- `requirements.txt` - explicitly declares bounded Pydantic and PyYAML dependencies used by the profile boundary.
- `task_plan.md`, `findings.md`, `architecture/data-contracts.md`, `architecture/system-overview.md`, and `CHATGPT_HANDOFF.md` - record the completed scope, contract, operational rules, verification, and handoff.

### Commands run

- `.\\.venv\\Scripts\\python.exe -c "import yaml; print(yaml.__version__)"` - confirmed PyYAML `6.0.3` is available in the local environment.
- `.\\.venv\\Scripts\\python.exe -m pytest -q tests\\test_candidate_profile.py` - `8 passed in 0.34s`.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` was attempted twice, but did not complete: the pre-existing FastAPI/Starlette `TestClient` setup hung before test execution while its async backend attempted a Windows `socket.socketpair()` call. A direct `socket.socketpair()` probe also hung. This is an environment/runtime blocker rather than a profile test failure.
- `.\\.venv\\Scripts\\python.exe -m compileall -q app` completed, and the isolated profile suite was rerun after final cleanup: `8 passed in 0.26s`.
- `git check-ignore --no-index -v candidate_data/profile.yaml candidate_data/resumes/resume.pdf` could not run because this checkout has no `.git` directory. The automated profile test verifies the required private paths remain present in `.gitignore`.

### Implementation and safety result

- YAML is the local source of truth and all reads/writes pass Pydantic validation. Profile structure/version are mandatory; approved optional candidate values can remain absent.
- Invalid or missing information stays explicit. Existing profile data is deep-merged and revalidated before an atomic replacement, so invalid updates do not overwrite valid data.
- Unknown keys are rejected, preventing accidental credential/session storage. AI-generated reusable answers are constrained to `unverified` until represented as explicitly `user_verified`.

### Next recommended task

- Milestone 4 candidate-profile acceptance criteria are verified by its focused suite. The complete legacy suite remains blocked by the local socket-pair runtime failure described above. Do not begin Milestone 5 - Greenhouse form discovery without explicit authorization.

## 2026-11-09 - TestClient/socket-pair investigation and full regression verification

### Checks performed

- Inspected the latest handoff and the existing FastAPI `TestClient` call sites; no candidate-profile implementation files were changed.
- Confirmed installed versions: CPython 3.11.5 (64-bit), FastAPI 0.162.0, Starlette 1.10.0, HTTPX 0.28.1, pytest 8.4.2, and AnyIO 4.16.0.
- Ran `pip check`: `No broken requirements found.` FastAPI's installed metadata requires `starlette>=0.46.0`; Starlette's optional full HTTPX range is `>=0.27.0,<0.29.0`, which contains HTTPX 0.28.1.
- Ran a direct `socket.socketpair()` probe with a daemonized, cancelled diagnostic timer: it completed normally. The prior apparent probe hang is explained by a default non-daemon `threading.Timer`, which can keep a Python process alive even after the socket-pair call has returned.
- Ran a standalone `TestClient(app).get("/health")`: HTTP 200 with `{"status": "ok"}`.

### Verification

- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` - `18 passed, 1 warning in 4.42s`.
- The sole warning is the existing Starlette deprecation warning for its `httpx` TestClient path. It is non-blocking.

### Result

- No dependency compatibility issue or Windows socket/runtime blocker is present in the current environment. No broad dependency upgrade, framework addition, or candidate-profile change was made.
- The reliable full-suite command is `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` (or the normal `-q` form when concise output is preferred).
- Do not begin Milestone 5 - Greenhouse form discovery without explicit authorization.

## 2026-11-09 - Agent handoff to Claude Code and documentation consistency fixes

### Files created

- `CLAUDE.md` - Claude Code guidance: commands, architecture summary, and invariants. It defers to `BLAST.md`, as BLAST.md §2.1 requires.

### Files modified

- `BLAST.md` - coding-agent line updated; §3.2 records the implemented feature-package layout as a deviation; §4.1 and §9 Milestone 0–4 checkboxes synchronized with `task_plan.md`, with the Playwright public-page and SQLite-update gaps left unticked and explained.
- `task_plan.md` - status line clarified; Milestone 2 now separates the manual system-Chrome check from the unverified Playwright public-page step; Milestone 5 lists the seven supported control types from BLAST.md; open Milestone 5 decisions recorded.
- `findings.md` - stale gate and Task 0 text labelled historical; review outcome recorded.
- `architecture/data-contracts.md` - implementation-status table; complete implemented `JobRecord` shape; explanation of why `"pending"` is not used.
- `architecture/browser-and-form-discovery.md` - documents `read_page_html` and the page-close and shutdown behavior that is actually implemented.
- `CHATGPT_HANDOFF.md` - status corrected, missing Milestone 4 files listed, "Next recommended task" moved to the end.

### Verification

- Documentation only; no application code or tests changed.
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` (run during the pre-change review) - `18 passed, 1 warning in 9.21s`.

### Next recommended task

- Decide the agreed Greenhouse test pages and the pre-run field-ID/storage approach, then explicitly authorize Milestone 5 - Greenhouse form discovery.

## 2026-11-09 - Milestone 5: Greenhouse form discovery (authorized by the user)

### Files created

- `app/form_discovery/__init__.py`, `models.py`, `dom_scan.py`, `builder.py`, `service.py`, `__main__.py` - transient, read-only discovery package and supervised CLI.
- `tests/fixtures/form_discovery/application_form.html` - synthetic Greenhouse-like form; no real data.
- `tests/test_form_discovery.py` - 40 tests: controls, labels, required states, unsupported/custom controls, malformed markup, gates, read-only/no-submit, no sensitive values, ID format and uniqueness, repeatability, API trigger and validation.
- `tests/test_form_discovery_service.py` - 5 tests: transience (no files written, no retained state), navigation and inspection failure reports with browser cleanup, one-at-a-time lock, CLI URL validation.

### Files modified

- `app/browser/browser_session.py` - added `inspect_page(url, inspector)`, which always closes the page. Existing methods are unchanged.
- `app/main.py` - added `POST /form-discoveries` (200 returns a report, 409 if busy, 422 for a non-Greenhouse URL). No retrieval endpoint, by design.
- `architecture/browser-and-form-discovery.md` - page-inspection section and the full form-discovery SOP.
- `architecture/data-contracts.md` - Milestone 5 discovery-report contract and differences from §5.3.
- `architecture/system-overview.md` - form-discovery component boundary.
- `BLAST.md` - Milestone 5 checkboxes, with clarifications on transient storage and on not capturing current values; Milestone 2 and §4.1 Playwright public-page items ticked with the 2026-11-09 evidence.
- `task_plan.md`, `findings.md`, `CHATGPT_HANDOFF.md`, `README.md`, `CLAUDE.md` - status, decisions, live observation, usage.

### Commands run

- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_form_discovery.py tests/test_form_discovery_service.py`:
  - First run: `4 failed, 39 passed`. Two failures came from starting a second Playwright sync instance while the module-scoped session was alive, so those tests moved to their own module. One came from a `data:` URL embedding the fixture HTML (including the hidden value) in `requested_url`/`final_url`; the check now covers fields and issues only. The fourth (transience) had the same nested-instance cause.
  - After fixes: `44 passed, 1 warning`. After the live-page fixes: `45 passed, 1 warning`.
- `.\.venv\Scripts\python.exe -m app.form_discovery "https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us"`, run twice, headless, read-only, **not user-supervised**:
  - Run 1 succeeded (exit 0, `partial`, 41 controls) and exposed three classification defects: helper inputs, the CAPTCHA response field, and "Attach" file labels.
  - Run 2, after the fixes: `partial`, 12 supported / 0 ambiguous / 8 unsupported / 21 informational. See `findings.md`.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`63 passed, 1 warning in 11.47s`**. The only warning is the existing Starlette TestClient deprecation notice.
- `ls -la data` - `jobcopilot.sqlite3` is unchanged (still timestamped 2026-11-08 06:13); discovery wrote nothing.

### Limitations

- User-supervised live verification on the primary page is pending. The secondary test page URL has not been supplied.
- Greenhouse comboboxes (Country and the screening questions) are `unsupported` because their options need interaction to discover.
- The invisible-CAPTCHA-as-warning classification needs user confirmation.

### Next recommended task

- The user runs the supervised live discovery on the primary page and supplies the secondary page URL. Milestone 6 must not begin without separate explicit authorization. *(Superseded by the 2026-11-09 verification entry below.)*

## 2026-11-09 - Milestone 5 verification: supervised live runs and credential-field protection

Authorized by the user: continue Milestone 5 verification only. Milestone 6 was not started.

### Files modified

- `app/form_discovery/models.py` - added field status `restricted`, `DiscoveredField.sensitive`, issue code `credential_field`, and `DiscoverySummary.restricted`.
- `app/form_discovery/builder.py` - added the credential-like rule (`password`, `passcode`, `passphrase` in any label candidate, `name`, or `id`) and the `restricted` status.
- `tests/test_form_discovery.py` - 8 new tests (1 + 1 + 5 parametrized + 1) and two summary assertions updated for the new `restricted` key.
- `architecture/browser-and-form-discovery.md`, `architecture/data-contracts.md`, `findings.md`, `task_plan.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md` - results, contract changes, and status.
- No change to `dom_scan.py`, `service.py`, `app/main.py`, the browser session, or candidate data.

### Commands run (the read-only discovery runs wrote nothing)

- `.\.venv\Scripts\python.exe -m app.form_discovery "https://job-boards.greenhouse.io/guidepoint/jobs/8893804002" --headed` - exit 0, `partial`, 44 controls: 13 supported, 0 ambiguous, 9 unsupported, 22 informational, no page issues. A headless re-run gave the same counts.
- `.\.venv\Scripts\python.exe -m app.form_discovery "<primary URL>" --headed` - exit 0, `partial`, 37 controls: 12 supported, 0 ambiguous, 6 unsupported, 19 informational, no page issues. This matches the user-supplied supervised result. A headless re-run gave the same counts.
- Same command on the primary page after the code change, headed - 37 controls: 11 supported, 0 ambiguous, 6 unsupported, 19 informational, 1 restricted ("Website Password (if applicable)", `sensitive`, `credential_field`). Secondary page after the change: unchanged (13 / 0 / 9 / 22 / 0 restricted).
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_form_discovery.py` - first run `1 failed, 47 passed` (the summary-dict assertion in the page-helper test lacked the new `restricted` key). Fixed.
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`71 passed, 1 warning in 15.63s`** (63 before, plus 8 new). The only warning is the known Starlette TestClient deprecation.

### Verification of Milestone 5 guarantees

- **Transient storage:** `data/jobcopilot.sqlite3` is still timestamped 2026-11-08 06:13:59. A listing of files modified in the previous 30 minutes (excluding `.venv`, caches, and `__pycache__`) showed only the three edited code files, so no discovery output was written. Existing tests cover no-file-writes and no-retained-state.
- **No filling or submission:** the existing read-only test (no fill, click, focus, keydown, or submit events, and the URL unchanged) passed in the full suite.
- **No candidate-data access:** the existing static test on the package passed. No candidate data was read.
- **Browser cleanup:** 0 Playwright Chromium processes were running after the live runs, and the service tests for navigation and inspection failures passed.

### Errors and limitations

- The earlier 41-control figure (unsupervised) is not reproducible; the exact differing controls cannot be identified because results are transient. The hypothesis is recorded as unverified in `findings.md`.
- CAPTCHA detection depends on timing: earlier runs saw an invisible-CAPTCHA warning and an iframe, and all later agent runs saw neither. A bounded extra wait is proposed but not implemented.
- Invisible-reCAPTCHA-as-warning still needs explicit user confirmation.
- Combobox options stay undiscovered by design.
- A lone required checkbox on the secondary page is labelled only "Yes". Recorded, not changed.
- The user's supervised primary-page JSON was not available to the agent; only the summary counts supplied in the message were compared.

### Next recommended task

- The user decides: (1) confirm invisible reCAPTCHA as a warning, (2) whether to add a bounded pre-scan wait for CAPTCHA detection, and (3) whether Milestone 5 is accepted. Milestone 6 needs separate explicit authorization.

## 2026-11-09 - Milestone 5 closure: bounded pre-scan wait and acceptance

Authorized by the user: implement the approved final decisions and close Milestone 5. Milestone 6 was not started.

### Files modified

- `app/form_discovery/dom_scan.py` - added `PRE_SCAN_WAIT_MS = 2000` and `scan_page(page, wait_ms=PRE_SCAN_WAIT_MS)`. The wait is clamped to 0 through 2000 ms and uses Playwright's passive `wait_for_timeout` after `load`.
- `tests/test_form_discovery.py` - 10 new tests (1 + 3 + 2 + 1 + 1 + 1 + 1); static fixtures use a `fast_scan` helper with `wait_ms=0`.
- `BLAST.md`, `CLAUDE.md`, `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `architecture/browser-and-form-discovery.md` - acceptance, decisions, and results.
- `architecture/data-contracts.md` - unchanged; the contract did not change.
- Not changed: `builder.py`, `models.py`, `service.py`, `app/main.py`, the browser session, candidate data.

### Commands run

- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_form_discovery.py` - `58 passed, 1 warning in 13.88s`.
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`81 passed, 1 warning in 20.91s`** (71 before, plus 10 new). The only warning is the known Starlette TestClient deprecation. Slowest: 2.89s `test_discovery_results_are_transient`.
- Live, headed, read-only, with the wait: primary `partial`, 41 controls (11 supported, 0 ambiguous, 8 unsupported, 21 informational, 1 restricted; warnings `captcha_present_invisible` and `iframes_not_inspected`); secondary `partial`, 48 controls (13 / 0 / 11 / 24; same warnings). Each run took about 6-7 seconds.
- A listing of controls that differ from the pre-wait runs showed the phone-country listbox, one combobox, one button, and the reCAPTCHA response textarea on each page.

### Verification of requirements

- Invisible reCAPTCHA is a warning and a visible challenge blocks: existing tests plus the new late-badge and late-challenge tests (the badge test also proves a no-wait scan misses it).
- Wait bound: fake-page tests prove the cap at 2000 ms, shortening only, and skipping; a real-browser test measured 1.9-3.5 s including scan overhead.
- No interaction: a browser test with capture-phase listeners for focus, blur, click, keydown, keyup, input, change, submit, scroll, and mousedown saw no events, scrollY 0, and active element BODY.
- Comboboxes and date-year inputs: a new test asserts both stay `unsupported`.
- Credential fields: the earlier regression tests passed in this run.
- Transience and cleanup: the service tests (no files in a temp directory, no retained state, browser closed after success, navigation failure, and inspection failure) passed. `data/jobcopilot.sqlite3` is still timestamped 2026-11-08 06:13:59, and 0 Playwright Chromium processes remained after live runs.
- No form was filled or submitted and no candidate data was read (existing tests passed).

### Errors and limitations

- The wait changes the live counts (see `findings.md`): the user-accepted 37 and 44 are pre-wait, and the latest are 41 and 48. This is documented, not hidden. A supervised user run of the post-wait code was not performed.
- CAPTCHA detection stays timing-dependent. The other accepted limitations are listed in `task_plan.md`.

### Milestone status

- **Milestone 5 - Greenhouse Form Discovery: ACCEPTED** by the user, with documented limitations.

### Next recommended task

- Await separate explicit user authorization for Milestone 6 - Field mapping. It is NOT authorized.

## 2026-11-09 - Milestone 6: Field mapping (explicitly authorized by the user)

Authorized: Milestone 6 only. Milestone 7 was not started.

### Review performed first

Read BLAST.md, CLAUDE.md, CHATGPT_HANDOFF.md, task_plan.md, findings.md, progress.md (latest entries), architecture/system-overview.md, data-contracts.md, browser-and-form-discovery.md, and the candidate_profile, form_discovery, and app/main.py implementations. `architecture/job-intelligence.md` and `app/job_intelligence/` were not opened in full; only `JobRepository` is used (by a test, to prove SQLite is untouched). The SOP was written before the code.

### Files created

- `architecture/field-mapping.md` - Milestone 6 SOP.
- `app/field_mapping/__init__.py`, `models.py`, `normalizer.py`, `aliases.py`, `safety_rules.py`, `mapper.py`, `service.py`.
- `tests/test_field_mapping.py` - 134 test cases (parametrized) covering the 24 required areas plus API tests.

### Files modified

- `app/main.py` - `field_mapping_service` singleton and `POST /field-mappings`.
- `architecture/data-contracts.md`, `architecture/system-overview.md`, `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`; `BLAST.md` section 9 checkboxes and a recorded status-set note only.
- Not changed: `app/candidate_profile/`, `app/form_discovery/`, `app/job_intelligence/`, `app/browser/`, existing tests, candidate data.

### Commands run and results

- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_field_mapping.py` - first run: all passed. I then tightened one weak assertion (it ended in an `or` that hid a real gap: a vaguely labelled select with Male/Female options was not classified). The gender and race rules were extended to recognise those option words, and the test now asserts the category exactly.
- A throwaway in-process check removed the credential rule and confirmed the Website Password guard then fails (status became `unmapped`), so that test can fail.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`215 passed, 1 warning in 23.60s`** (81 before, 134 new). The one warning is the known Starlette TestClient deprecation. Slowest: 3.98s `test_browser_session_captures_title_and_url`.
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0.
- `data/jobcopilot.sqlite3` is still timestamped 2026-11-08 06:13.

### Verification of requirements

- Website Password is restricted for text, textarea, email, url, and combobox controls, with and without the Milestone 5 flag, and by label, name, or id; a reusable answer for that question is never proposed.
- Work authorization, sponsorship, citizenship/immigration, race, gender, disability, veteran, and EEO labels are restricted for text, select, and radio controls; supplied profile values never leak into the report.
- Unverified `ai_generated` and unverified user answers are never proposed; a verified answer wins over an unverified one; conflicting verified answers are manual.
- Comboboxes and date-year inputs stay `unsupported` even with a mappable label. Null, blank, and missing values never give a proposal.
- Transience: no files created (tested with `chdir` to an empty directory), service holds no state, profile bytes and object unchanged, a SQLite file unchanged, no log records, and a static AST test finds no browser, sqlite, logging, network, file-write, or fill/click calls in the package.
- No browser was started by any mapping test. No live Greenhouse mapping run was performed; live pages were not touched in this milestone.

### Errors and limitations

- No live end-to-end run (discovery then mapping on a real page) was performed; results are from synthetic fixtures only.
- First/last name fields cannot be mapped (schema has only `full_name`). Choice controls need an exact option match. The restricted registry is label-based; Milestone 7 human review is the backstop. See the SOP for the full list.

### Milestone status

- **Milestone 6 - Field Mapping: implemented, awaiting user acceptance.**

### Next recommended task

- User review of Milestone 6. Then, only with separate explicit authorization, Milestone 7 - Human review and mapping approval. It is NOT authorized.

## 2026-11-09 - Milestone 7: Human review and mapping approval (explicitly authorized by the user)

Authorized: Milestone 7 only (review and approval; no filling). The next milestone was not started. The user also stated that Milestone 6 was accepted.

### Review performed first

Read BLAST.md, CLAUDE.md, CHATGPT_HANDOFF.md, task_plan.md, findings.md (headings and the Milestone 6 section), progress.md (latest entries), architecture/system-overview.md, data-contracts.md (headings and the Milestone 6 section), field-mapping.md, and the form_discovery models, candidate_profile models and service, field_mapping models, service, safety_rules, aliases, and the start of the mapper. `architecture/browser-and-form-discovery.md` was not opened in full (no browser code is touched). The SOP was written after the design but alongside the code, and was completed before the final test run.

### Files created

- `architecture/review-and-approval.md` - Milestone 7 SOP.
- `app/mapping_review/__init__.py`, `models.py`, `digest.py`, `corrections.py`, `service.py`, `routes.py`.
- `app/templates/mapping_review/base.html`, `new.html`, `review.html`, `error.html`; `app/static/review.css`.
- `tests/test_mapping_review.py` - 74 test cases.

### Files modified

- `app/main.py` - static mount, `mapping_review_service` singleton, router include. Existing routes unchanged.
- `requirements.txt` - `jinja2>=3.1,<4.0`.
- `architecture/data-contracts.md`, `architecture/system-overview.md`, `architecture/field-mapping.md` (notes only; Milestone 6 behaviour unchanged), `BLAST.md` (a recorded note on the milestone split, two ticked review boxes, Milestone 6 heading now ACCEPTED), `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`, `README.md`.
- Not changed: `app/candidate_profile/`, `app/form_discovery/`, `app/field_mapping/`, `app/job_intelligence/`, `app/browser/`, existing tests, candidate data, SQLite.

### Commands run and results

- `.\.venv\Scripts\python.exe -m pip install "jinja2>=3.1,<4.0"` - installed Jinja2 3.1.6 and MarkupSafe 3.0.4.
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_mapping_review.py` - first run stopped on one failing test: a bug in my test (it inspected the view returned at start time instead of re-fetching it). Fixed the test. Second run had 2 failures, both test bugs (a static check that flagged `datetime.replace` as a file write; a Milestone 6 endpoint call sent without a JSON content-type). Both fixed. Then **74 passed**. No application code changed to make a test pass.
- I then tightened two weak assertions (one ended in `or True`; one variable was unused) and ran three throwaway mutations, each restored and confirmed with `diff`: skipping revalidation (2 tests fail), skipping the signature check (15 fail), removing the restricted guard in the eligibility function (1 fails; see findings.md for why only one).
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`289 passed, 1 warning in 41.40s`** (215 before, 74 new). The one warning is the known Starlette TestClient deprecation. Slowest: 3.09s `test_discovery_results_are_transient`.
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0.
- `data/jobcopilot.sqlite3` is still timestamped 2026-11-08 06:13.

### Verification of requirements

- Screen: every discovered field is rendered, with label, id, control, required state, proposed value, source path, match basis, confidence, safety class, explanation, and status, in separate sections for proposed, approved, rejected, manual-required, unmapped, unsupported, restricted, and informational fields.
- Restricted fields (Website Password, work authorization): no value rendered or returned (the synthetic work-authorization and password strings never appear in the HTML or JSON); approve, reject, correct, manual, and reopen all return 409; they stay visible after completion and appear in the artifact as `restricted`.
- Unsupported: a combobox with the canonical label "City" refuses every decision. A test forges a mapper result that says `matched` for a combobox and the eligibility guard still refuses it.
- Corrections: validated per control (email, phone, URL, option, length, control characters, blank, equal-to-proposal); errors never echo the value; profile bytes and mtime unchanged after corrections and completion; corrected values carry `user_provided_for_this_application`.
- Unverified AI-generated answers: stay `manual_required`, never shown, approval refused.
- Integrity: digest is deterministic and order-independent, and changes with any result, discovery id, profile fingerprint, or rules version; 12 tamper variants are rejected with 403; an artifact cannot be moved to another review or discovery; a changed profile, removed or invalid profile, changed rules, or changed mapping invalidates open and completed reviews; a restarted service rejects old artifacts; expiry, wipe, and purge work with an injected clock.
- Transience: no files in an empty working directory, no log records, SQLite untouched, static AST test finds no browser, sqlite, logging, network, file-write, or fill/click calls in the package.
- No browser was started by any Milestone 7 test, and no live Greenhouse page was touched.

### Errors and limitations

- The first attempt to apply documentation edits failed on a shell heredoc parse error before running anything; I reran it from a script file.
- The review screen was not viewed in a real browser; only the rendered HTML is tested. HTMX is not used (plain forms).
- Only matched fields can be corrected. The whole-profile fingerprint is conservative. The discovery report is client-supplied and unsigned. Details in `architecture/review-and-approval.md`.

### Milestone status

- **Milestone 6 - Field Mapping: ACCEPTED** (per the user).
- **Milestone 7 - Human Review and Mapping Approval: implemented, awaiting user acceptance.**

### Next recommended task

- User review of Milestone 7. Then, only with separate explicit authorization, the filling milestone (the user's "Application Form Filling"). It is NOT authorized.

## 2026-11-10 - Milestone 7: final UI acceptance verification (verification only)

Authorized: UI acceptance verification of Milestone 7. No Milestone 8 work, no new functionality, no approval-logic changes (no defect found).

### Files changed
- `progress.md`, `CHATGPT_HANDOFF.md` (documentation only). No application, test, template, or candidate-data files changed.
- Throwaway scripts (not in the repo): `launcher.py` and `driver.py` in the session scratchpad `...\scratchpadccept\`, plus screenshots in `...ccept\shots\`.

### Commands run
- Launch (documented procedure, via a launcher that imports `app.main:app`): `.\.venv\Scripts\python.exe -m uvicorn --app-dir <scratchpad>ccept launcher:app --port 8765`. The launcher only swaps `mapping_review_service` for one pointed at a synthetic profile, with a file-based test clock and a drift flag. (`candidate_data/profile.yaml` does not exist in this checkout, and real data was not to be used.)
- `.\.venv\Scripts\python.exe <scratchpad>ccept\driver.py` - Playwright headless Chromium against the live server. Run 1: 61 checks, 58 passed, 3 failed. All 3 were driver bugs: it expected lowercase text where CSS capitalizes badges, it used the wrong artifact key (`value` instead of `approved_value`, so the tamper request was a 422 schema error), and it counted deliberate 4xx responses as console errors. Fixed in the driver only. Run 2: **61 checks, 61 passed**.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **`289 passed, 1 warning in 26.35s`** (known Starlette TestClient warning).
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0.
- `data/jobcopilot.sqlite3` timestamp still 2026-11-08 06:13.

### Results (all observed in the browser)
- Review operations: proposed mappings, approve, reject, reopen, correct (text/tel/select), manual handling, restricted fields, unsupported fields, completion summary, UI verify - all working as specified. Corrections did not alter the profile file.
- Integrity: valid verify OK; modified approved value, bad token, malformed token, and removed approved field -> 403 `token_invalid`; modified profile -> 409 invalidated (`profile_changed`); changed mapping -> 409 invalidated (`mapping_changed`); expired -> 410, contents wiped; restart -> old artifact rejected (403 `token_invalid`) and review page 404 with a readable message; a new review supersedes the old.
- UX: no overlap, clipping, or overflow at 1280px and 390px (geometry checks, and screenshots viewed for pending and complete states); clear status badges; restricted values never shown (synthetic secrets absent from all HTML and the artifact); error messages readable and do not echo values; incomplete review cannot be completed (disabled button, forced submit and API both refused).
- Architecture note: the UI uses Jinja2 plain forms, not HTMX. HTMX was not introduced; it needs explicit approval.

### Limitations
- Headless Chromium on Windows only; light theme only; no other browsers or dark mode viewed.
- Expiry and mapping drift were simulated with a test clock and a drift flag in the launcher (the in-repo tests cover the same cases with real code paths); no real 60-minute wait.
- Tampering was done by sending modified artifacts through the JSON API from the page context, not by editing page content.
- Both artifact timestamps and ids are synthetic-run values; nothing from this run is stored.

### Milestone status
- Milestone 7 remains: implemented, UI-verified, awaiting user acceptance. Milestone 8 (Application Form Filling) is NOT authorized.

## 2026-11-10 - Milestone 7 acceptance recorded (documentation only)

Authorized: the user formally accepted Milestone 7. Documentation update only; no application code, tests, or templates changed; Milestone 8 not started.

### Files changed
- `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, and the status line in `CLAUDE.md` (kept consistent with the handoff). Earlier entries were preserved; changes are a status edit plus appended notes.

### Recorded
- Milestone 7 - Human Review and Mapping Approval: **ACCEPTED** (2026-11-10).
- Jinja2 plain forms retained; HTMX not used and will not be introduced in V1 without separate approval.
- Browser UI verification: 61/61 checks passed. Full regression: 289 passed, 1 warning (both as run on 2026-11-10; no new test run was needed for this documentation-only change).
- All approval integrity and security limitations remain documented (see `findings.md` and `architecture/review-and-approval.md`).

### Commands run
- None besides reading and editing the documentation files.

### Milestone status
- Milestones 1-7 accepted. **Milestone 8 (Application Form Filling) is NOT authorized.**

### Next recommended task
- Await separate explicit authorization for Application Form Filling, which must consume a verified approval artifact.

## 2026-11-10 - Documentation cleanup: status reconciliation (documentation only)

No application code, tests, or dependencies changed. No commands run besides reading, searching (grep), and editing docs.

### Files changed
`task_plan.md`, `findings.md`, `BLAST.md`, `CHATGPT_HANDOFF.md`, `progress.md`, plus consistency edits to `CLAUDE.md` and `architecture/system-overview.md`. History preserved; superseded text is labelled HISTORICAL rather than deleted.

### Recorded
- UI decision: FastAPI + Jinja2 plain HTML forms; HTMX not used and not to be introduced in V1 without separate approval. Earlier 'Jinja2 + HTMX' statements are labelled historical.
- Milestone 6: ACCEPTED (2026-11-09) everywhere (stale 'awaiting acceptance' headings annotated). Milestone 7: ACCEPTED (2026-11-10).
- Milestone 8 - Application Form Filling: NOT AUTHORIZED, stated in task_plan.md, BLAST.md, CHATGPT_HANDOFF.md, findings.md.
- Conflict found and annotated: BLAST.md/task_plan.md still number 'Application tracking' as Milestone 8, while the user's Milestone 8 is Application Form Filling. Not renumbered; a numbering note was added at both places.
- Not changed (kept as dated history): earlier progress.md entries that say 'awaiting acceptance' or 'HTMX not vendored'.

## 2026-11-10 - Milestone 8: Application Form Filling (IMPLEMENTED; awaiting user acceptance)

Authorized: the user explicitly authorized Milestone 8 (controlled, human-supervised filling from a verified Milestone 7 approval artifact). Automatic submission, Milestone 9 and later milestones were NOT authorized and were not started.

Intended change stated before editing: a new `app/application_execution/` package plus three small changes to existing files (`BrowserSession.open_interactive_page`, `MappingReviewService.approved_discovery`, `app/main.py` wiring).

### Files created
- `app/application_execution/`: `__init__.py`, `models.py`, `approval_gate.py`, `page_verifier.py`, `locator_resolver.py`, `resume_resolver.py`, `fill_planner.py`, `fill_executor.py`, `readback_verifier.py`, `browser_worker.py`, `service.py`, `routes.py`.
- `app/templates/application_execution/`: `base.html`, `new.html`, `execution.html`, `error.html` (plain Jinja2 forms; existing `app/static/review.css` reused).
- `tests/test_application_execution.py` (75 tests).
- `architecture/application-execution.md` (new SOP).

### Files modified
- `app/browser/browser_session.py`: added `open_interactive_page(url)` (returns the live page; the session still owns its release). No existing method changed.
- `app/mapping_review/service.py`: added `approved_discovery(artifact)`: full `verify`, then a deep copy of the reviewed snapshot; no state change. Approval lifecycle, HMAC and invalidation untouched (all 74 Milestone 7 tests still pass).
- `app/main.py`: `application_execution_service` (headed `BrowserSession`, `atexit` shutdown) and the execution router.
- Docs: `architecture/system-overview.md`, `data-contracts.md`, `review-and-approval.md`, `task_plan.md`, `findings.md`, `BLAST.md` (milestone 7 status sync only), `CLAUDE.md`, `CHATGPT_HANDOFF.md`, this file.

### Commands run
- `.\.venv\Scripts\python.exe -m pytest -q` (baseline before changes): `289 passed, 1 warning in 53.15s`.
- `.\.venv\Scripts\python.exe -m pytest tests/test_application_execution.py -q` (several runs while fixing; 8 failures in the first full run, then 1, then 0): final module run `76 passed` (before one placeholder test was deleted, leaving 75).
- `.\.venv\Scripts\python.exe -m compileall -q app`: exit 0.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` (final, full): **`364 passed, 1 warning in 364.08s (0:06:04)`** (289 existing + 75 new). The one warning is the known Starlette TestClient deprecation.
- Mutation checks (throwaway edits, restored): skipping the structure comparison fails the changed-label test; removing the gate's explicit `provider.verify` fails nothing because `approved_discovery` verifies too.

### Defects found and fixed during the work
- Live field ids differ per discovery, so the first end-to-end run skipped every field as `changed_since_preview`; results and operations are now keyed by the approved field id.
- A routed 302 redirect bypassed Playwright routing and reached the real network (observed once, in a debug run: an unexpected Greenhouse error URL). Tests no longer use 3xx; changed locations use `history.replaceState` and the cross-host verdict is tested on a synthetic scan. No test depends on the external network.
- Test mistakes fixed: `fill` fires `input`, not `change`; a relative SQLite path evaluated after `chdir`; a missing temp directory.

### Behaviour delivered
- Approval gate (reuses `MappingReviewService.verify`), live page verification (reopen reviewed URL, gates, identity, fresh discovery, canonical structural fingerprint, abort on mismatch), locator resolution, value-free preview, explicit `confirm_fill` and separate `confirm_upload`, fill with read-back per field then a final verification pass, stop on first failure, cancellation, explicit state machine, one operation at a time, window left open after filling, never submits.
- Supported controls: text, email, tel, url, textarea, native select, radio group, checkbox, checkbox group (dormant: the mapper proposes none), file (the one approved resume). Manual: comboboxes, date-year and other unsupported inputs, custom ARIA, contenteditable, iframes, wizards. Restricted fields are never touched.

### Verification limits (be precise)
- **Synthetic fixture tests only** (real Chromium, synthetic pages at a fake Greenhouse URL through request routing). **No live Greenhouse run was performed**; per the authorization it needs direct user supervision (headed, synthetic data first, no submission). A fixture result is not a live result.
- The real-app headed browser launch (`BrowserSession(headless=False)`) was not exercised by tests (they use headless sessions). The execution HTML pages were rendered in tests but not inspected in a browser window.
- The full suite now takes about 6 minutes because each execution test launches Chromium.

### Milestone status
- Milestones 1-7 accepted. Milestone 8 implemented, awaiting acceptance. Milestone 9 and later: NOT authorized.

### Next recommended task
- Await the user's acceptance and a supervised live test on one approved public Greenhouse page; then separate authorization for the next milestone (application tracking is the original next item).

## 2026-11-10 - Milestone 8: supervised live test (Guidepoint, user-supervised, headed)

Page: secondary test page `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`. Synthetic profile (Alex Example, in a temp folder; the real `profile.yaml` was not used). A throwaway driver (deleted afterwards) ran live discovery, review with approve-all on eligible fields, then execution start; it paused at the preview until the user said "go".

- Discovery: partial; 13 supported, 11 unsupported, 24 informational, 0 restricted; warnings `captcha_present_invisible`, `iframes_not_inspected`.
- Preview: job "Survey Data Automation Specialist" at Guidepoint; will fill Email, Phone, LinkedIn Profile; restricted: "Do you have the right to work in India?"; manual: names, Resume/CV, open questions; unsupported: comboboxes and date-year inputs.
- Result: state `completed`, all 3 attempted fields `filled_verified`, `all_attempted_verified: true`. Nothing submitted, no CAPTCHA/login/OTP, no pre-existing values. The user then closed the browser; the driver released its session.
- Not exercised live: resume upload (the synthetic profile had no resume; upload would transmit a file to the employer's portal), pre-existing-value handling, blocked-gate handling, the execution HTML pages (the driver called the service directly). Read-back results come from the tool; the user's visual inspection result was not reported back to the agent. One page, one run.

## 2026-11-10 - Milestone 8 ACCEPTED; Milestone 9 (Controlled Application Submission) authorized and implemented

**Authorization.** The user formally accepted Milestone 8 and explicitly authorized Milestone 9 on 2026-11-10. The authorization supersedes the earlier rule that the user must always click the final submit button (recorded in `BLAST.md` §13; earlier text kept as history). Scope: one Greenhouse submission at a time, after a successful Milestone 8 execution and an explicit final confirmation of that exact application. Milestone 10 and later: NOT authorized.

### Files
- Created: `app/application_submission/` (`__init__.py`, `models.py`, `repository.py`, `inspection.py`, `submit_locator.py`, `submit_executor.py`, `outcome_verifier.py`, `service.py`, `routes.py`); `app/templates/application_submission/` (`new.html`, `submission.html`, `error.html`); `tests/test_application_submission.py`; `architecture/application-submission.md`; `.tmp/ui_verify_milestone9.py` (throwaway UI driver, not in version control).
- Modified: `app/application_execution/service.py` (in-memory `ExecutionHandoff` kept after a completed fill; `handoff()`, `browser_open()`, `release_handoff()`, `set_submission_busy_probe()`; refuses release/supersede while a submission is preparing or in flight; wording), `app/application_execution/models.py` (the `submission` sentence), `app/templates/application_execution/{base,new,execution}.html` (wording; a "Prepare the final submission review" button on a completed execution), `app/main.py` (repository, service, router, `atexit`), `BLAST.md` (§13 amendment, invariant 3 note), `architecture/{application-lifecycle,data-contracts,system-overview}.md`, `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`.

### Flow
`POST /submissions {execution_id}` (inspect only) -> execution `completed` with its browser open and the application not already locked -> approval re-verified -> fresh live discovery on the browser thread -> gates, Greenhouse host, identity, structure vs. the reviewed snapshot, fingerprint equal to the filled page -> read-back of every automatically filled value -> unresolved required fields listed -> company/title identified -> exactly one native submit control, form action host allowed -> final review with a binding digest (`awaiting_final_confirmation`) -> `POST /submissions/{id}/confirm` with three explicit flags, the digest and an attestation per unresolved required field -> on the browser thread: full re-inspection, digest must match, presence check of attested fields, atomic SQLite claim, ONE `Locator.click()`, read-only evidence polling -> `submitted` (positive portal evidence) or `submission_unknown` (never retried; the user reconciles).

### State machine and persistence
- `preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting -> submitted | submission_unknown`; `blocked`, `failed_before_submission`, `cancelled` when nothing was clicked; `submission_unknown -> submitted | not_submitted` only by explicit user reconciliation. Illegal transitions raise.
- SQLite table `application_submissions` (same file as `jobs`): identifiers, company, title, URL without query, timestamps, state, evidence type and safe reference, reason codes, two counts. Partial UNIQUE index: one `submitting|submitted|submission_unknown` row per application key. The claim is one atomic UPDATE committed before the click. At start, `submitting` becomes `submission_unknown` and unclaimed rows become `cancelled`. No form values, credentials, HTML or screenshots.

### Commands and results
- `.\.venv\Scripts\python.exe -m pytest tests/test_application_submission.py -q` - 66 passed, 1 warning.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` - **430 passed, 1 warning** (364 before; 66 new). The warning is the known Starlette TestClient deprecation (`StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`).
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0, no output.
- Mutation checks (throwaway edits by a harness that always restores the file; each run of `tests/test_application_submission.py -x`): 12 of 12 killed - removing the final-confirmation guard, the state guard (duplicate callback/double click), the partial UNIQUE index, the lock lookup, positive-result verification, the pre-click inspection, the click-time digest comparison, the single-control rule, the evidence requirement in the repository, the claim before the click, the manual attestation requirement, and the value read-back. The digest-comparison mutant survived the first run (65 tests); a test was added (`test_a_change_only_the_binding_digest_covers_invalidates_the_confirmation`) and it is now killed.
- Headed UI verification (`.\.venv\Scripts\python.exe .tmp\ui_verify_milestone9.py`; real app under uvicorn, the app's own headed Chromium routed to the local receiver, a second headed Chromium driving the real HTML pages; synthetic data): 25/25 checks passed over two scenarios - (a) receiver confirms: preview, fill, separate prepare button, final review names company and role, the action reads "Submit application to Example Co", a click with no ticks is refused, reload does not submit, an unattested/empty required field is refused, then `submitted` with exactly one POST, evidence shown, a repeated confirm callback returns 409, the database row is `submitted`; (b) receiver gives no confirmation: `submission_unknown`, still exactly one POST, reconcile refused without the tick, then recorded as not submitted. The review-screen screenshot was inspected.

### Defects found and fixed during the work
- The persisted row was not moved to `awaiting_final_confirmation`, so the claim could never succeed; found before the first test run and fixed.
- The busy probe took the submission lock while the execution service held its own lock (lock-order risk); the probe is now lock-free.
- UI driver: Playwright's sync API cannot start a second instance on the driver's thread, so both synthetic environments are built before the driver starts.

### Limitations
- **No real employer application was submitted, and no live Greenhouse page was contacted for Milestone 9.** All results are from synthetic pages at a fake Greenhouse URL through Playwright routing with a local receiver. A fixture result is not a live result. The real `data/jobcopilot.sqlite3` has the new table with 0 rows.
- The confirmation vocabulary is small (three text patterns, one URL pattern). A real portal confirmation that is not recognised gives `submission_unknown`, never a false `submitted`; Greenhouse's real confirmation page has not been observed.
- Manual values are attested, not inspected (non-restricted fields get a presence-only check). Required detection depends on discovery's `required` state.
- Only a `completed` execution is submittable; `partial` is not, and a form with no automatically filled field is `nothing_verified`. Any answerable-field change (including a conditional question revealed by the user's own answers) blocks and needs a new review.
- Script-driven submission (no native control inside a `<form>`) and iframes are unsupported.
- If the outcome cannot be written after a confirmed click, the row stays `submitting` and becomes `submission_unknown` at the next start (fail closed).
- The UI driver ran on Windows Chromium only; it lives in `.tmp/`.

### Deviations
- Deviations: (1) a `blocked` submission keeps the browser window open (the authorization's section 9 says release on block) so the user can handle a gate or manual step and re-prepare; it is released by "Release browser", cancel, a new execution, or shutdown. (2) Extra states `preparing` (internal) and `not_submitted` (user-reconciled negative outcome). (3) Importing `app.main` now creates the `application_submissions` table in `data/jobcopilot.sqlite3` and runs restart recovery (database only; no browser).

### Milestone status
- Milestones 1-8 accepted. Milestone 9 implemented, awaiting user review and acceptance. Milestone 10 and later: NOT authorized.

### Next recommended task
- User review and acceptance of Milestone 9. A first real submission, if wanted, must be a user-chosen application under direct supervision, with the user's own final confirmation on that exact application; it must not be done merely to demonstrate the feature.

## 2026-11-10 - Milestone 9 review corrections (no new features; Milestone 10 not started)

Scope per the user's review: (1) move database initialization out of the import of `app.main` into a controlled startup; (2) full regression, compileall and a mutation re-run for browser release, atomic claim, duplicate protection and uncertain outcomes; (3) a supervised non-submitting live check. Update the SOP, `progress.md` and `CHATGPT_HANDOFF.md`.

### Files changed
- `app/application_submission/repository.py`: constructor has no side effects; new `initialize()` (directory, table, partial UNIQUE index, then `recover_interrupted()`; idempotent; returns rows recovered). Contract unchanged.
- `app/main.py`: `lifespan` (`asynccontextmanager`) calls `submission_repository.initialize()`; `FastAPI(..., lifespan=lifespan)`.
- `tests/test_application_submission.py`: `initialize()` calls in `build()` and the repository tests; assertion that restart recovery returns 2 and `initialize()` is idempotent; new test `test_importing_or_constructing_has_no_database_side_effect_and_lifespan_initializes` (67 cases in the module).
- `architecture/application-submission.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md` (status line and the sentence about importing `app.main`), `task_plan.md`, `findings.md` (counts and wording).
- Throwaway, not in version control: `.tmp/live_m9_nonsubmitting.py`, `.tmp/live_m9_result.txt`, harness scripts in the scratchpad.

### Commands and results
- `.\.venv\Scripts\python.exe -m pytest tests/test_application_submission.py -q -k "lifespan or repository_guards or restart or startup"` - 4 passed, 1 warning.
- From an empty directory: `import app.main` -> tables `['jobs']`; entering `TestClient(app.main.app)` as a context (lifespan) -> `['jobs', 'application_submissions']`.
- Mutation round 2: 11 of 11 killed (list in the SOP and handoff); every mutated file was restored and verified byte-for-byte by the harness; afterwards the guarded lines were grep-checked and no `*.mutbak` or "mutant" text remains.
- Full regression after the corrections: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` - **431 passed, 1 warning in 1012.44s (0:16:52)** (430 before; +1 lifespan test). The one warning is the known `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`; no new warning. The run was slow because the machine was busy (the earlier 430-test run took 292-345 s). `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0, no output. Focused run of the submission module before the full run: 67 tests.
- Live check: `.\.venv\Scripts\python.exe .tmp\live_m9_nonsubmitting.py` (exit 0). Live non-submitting verification (2026-11-10, supervised, headed; page `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`; driver `.tmp/live_m9_nonsubmitting.py`; synthetic profile "Alex Example" in a temporary folder, empty resume folder so no resume exists or is uploaded; temporary SQLite file, not `data/`; `submit_executor.click_once` was replaced by a function that raises and `confirm` was never called, so no click was possible): discovery `partial`, 47 controls, only warning `iframes_not_inspected`, final page = the requested host and path, title "Job Application for Survey Data Automation Specialist at Guidepoint" (identity verified). Milestone 7 approval: 3 fields. Milestone 8: preview named Survey Data Automation Specialist at Guidepoint; filled and read back Email, Phone, LinkedIn Profile (3 of 3, 0 failed, 0 pre-existing); one restricted question ("Do you have the right to work in India?") was never touched. Milestone 9 `prepare`: state `awaiting_final_confirmation`; company and title identified; destination `job-boards.greenhouse.io/guidepoint/jobs/8893804002`, form action host `job-boards.greenhouse.io`; exactly one native control "Submit application" found; 3 filled fields re-verified by read-back; resume status "not uploaded by JobCopilot"; 14 unresolved required fields listed for attestation (First Name, Last Name, Resume/CV, free-text questions, one consent checkbox, and 7 comboboxes of which one is restricted); warnings `captcha_present_invisible` and `iframes_not_inspected` shown; the persisted row was `awaiting_final_confirmation` with no attempt time. Browser handoff: the window stayed open after the review was prepared and for a 10-second observation window; cancelling the review released it (`browser_open` false). No CAPTCHA challenge, login, OTP or network restriction occurred. **Nothing was submitted and no click was attempted.** Not exercised live: the click, the portal's confirmation page, `submission_unknown` handling (these exist only in fixtures); a real submit control was only located, never clicked.
- The real `data/jobcopilot.sqlite3` table `application_submissions` still has 0 rows.

### Defects found during the corrections
- The first attempt to write the new mutation harness had escaping mistakes in the shell (a syntax error, so the harness never ran); the harness was rewritten as a file and run cleanly. No source file was touched by the failed attempt.
- No new defect was found in the product code by the mutation re-run or the live check.

### Limitations (unchanged plus one)
- The click, the portal's real confirmation page and `submission_unknown` remain verified only against local fixtures. The live check deliberately never clicked.
- The live fill typed synthetic values into the Guidepoint form in a temporary browser context that was then released; nothing was submitted or uploaded.

### Milestone status
- Milestones 1-8 accepted. Milestone 9 corrected, re-verified, awaiting user acceptance. Milestone 10 and later: NOT authorized.

### Next recommended task
- User review and acceptance of Milestone 9 as corrected. Do not start Milestone 10.

## 2026-11-11 - Milestone 9 ACCEPTED by the user (documentation only)

The user formally accepted Milestone 9 (Controlled Application Submission, as corrected on 2026-11-10: lifespan-based database initialization, full regression 431 passed with 1 warning, mutation re-run 11/11 killed, supervised non-submitting live check). No code was changed and no tests were run for this entry. Milestones 1-9 are now accepted. Milestone 10 and any later milestone are NOT authorized and need separate explicit user authorization. The original plan items "Application tracking" and "Reliability and V1 acceptance" remain unbuilt. No real application has been submitted.

## 2026-11-11 - Milestone 10: Application Tracking (explicitly authorized by the user; IMPLEMENTED; ACCEPTED 2026-11-11 - see the acceptance entry at the end of this file)

Authorized: Milestone 10 only (the original plan's "Application tracking" item; numbering recorded in `BLAST.md` §14). Milestone 11 (Reliability and V1 Acceptance) was NOT started.

### Review performed first

Read `BLAST.md`, `task_plan.md`, `findings.md`, `progress.md`, `CLAUDE.md`, `CHATGPT_HANDOFF.md`, `architecture/{data-contracts,application-lifecycle,application-submission,application-execution,system-overview}.md`, `app/main.py`, the Milestone 8 and 9 packages (models, services, routes, repository, inspection head), `app/job_intelligence/{models,repository}.py`, the templates and CSS, and the Milestone 8/9 test fixtures. Reported before coding: the only persisted entities were `jobs` and `application_submissions` (0 rows each in the real file); review and execution state were in memory; no history screen and no user-reported status existed.

### Files created
- `app/application_tracking/`: `__init__.py`, `models.py`, `repository.py`, `service.py`, `routes.py`.
- `app/templates/application_tracking/`: `base.html`, `history.html`, `detail.html`, `error.html`.
- `tests/test_application_tracking.py` (29 tests).
- `architecture/application-tracking.md` (new SOP).
- Throwaway, not in version control: scratchpad `ui_m10/launcher.py`, `ui_m10/driver.py`, screenshots; `.tmp/full_regression_m10.txt`, `.tmp/full_regression_m10_final.txt`.

### Files modified
- `app/application_execution/service.py`: optional `tracker` argument; `op.run_id`; `execution_started` call at operation creation; `_transition(..., reasons)` notifies the tracker; `_finish` passes its reasons; `_track` guard. Fill behaviour unchanged.
- `app/application_execution/models.py`: `ExecutionView.run_id` (optional).
- `app/application_submission/service.py`: optional `tracker` argument; `submission_started` after the row insert in `prepare`; `_transition(..., reasons)` notifies the tracker; reasons passed at the terminal call sites and `["user_reconciled"]` at reconciliation; `_track` guard. Gates, claim, click, evidence and persistence unchanged.
- `app/application_submission/repository.py`: read-only `list_all()`.
- `app/job_intelligence/repository.py`: read-only `find_by_application_url()`.
- `app/main.py`: `tracking_repository`, `application_tracking_service`, tracking router, `tracking_repository.initialize()` in the existing lifespan after the submission repository; tracker lambdas passed to the two services.
- `app/templates/mapping_review/base.html`, `app/templates/application_execution/base.html`: a link to `/applications`.
- `app/static/review.css`: nav, table, history status and report styles, `main.wide`, `.table-wrap`.
- `tests/test_application_execution.py`: `make_env(..., tracker=None)` pass-through only. `tests/test_application_submission.py`: the lifespan test also points `tracking_repository` at a temporary file (isolation; no assertion weakened).
- Docs: `BLAST.md` (§9 notes, §14 amendment), `architecture/{data-contracts,application-lifecycle,system-overview}.md`, `task_plan.md`, `findings.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`, `README.md`, this file.

### Commands run and results
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0 (several times).
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_application_execution.py tests/test_application_submission.py tests/test_health.py tests/test_job_intelligence.py -k "package or state_machine or repository_guards or nothing_runs or lifespan or health or repository or api"` (after the hooks, before the new tests) - `14 passed, 135 deselected, 1 warning`.
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_application_tracking.py -k "not real_fill and not blocked_and_cancelled and not tracking_failure"` - first run `1 failed, 25 passed`: the package static test flagged `type(error).__name__` (the name `type` is a forbidden Playwright action in the shared rule set); changed to `error.__class__.__name__`. Then the whole module: `29 passed, 1 warning in 8.59s`.
- Full regression (first, started before the last template/CSS fixes): `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` - **460 passed, 1 warning in 208.00s (0:03:28)** (431 before; +29 new). The one warning is the known `StarletteDeprecationWarning` for the httpx TestClient.
- Full regression (final, after every change): same command - **460 passed, 1 warning in 208.53s (0:03:28)**.
- Headless UI check of the real app (`uvicorn --app-dir <scratchpad>\ui_m10 launcher:app --port 8766`; the launcher swaps the tracking service, tracking repository and submission repository for a temporary seeded database, so `data/` was not touched; Playwright driver at 1280px and 390px): run 1 `14 passed, 2 failed` (desktop overflow of the eight-column table, and a driver expectation that the desktop pass had already changed); fixed with a wider history column, wrapping URLs and a scrollable table wrapper; run 2 `15/16` (a stale exact count in the driver after a second pass against the same server); run 3 **16 checks, 16 passed**: four runs listed, no horizontal page overflow at either width, technical and report columns present, blocked detail shows `captcha_challenge`, unknown detail keeps the technical outcome unknown next to the user's report, a report saved through the plain form leaves the workflow state unchanged, the timeline shows the report, unknown run renders the error page, the filling page links to the history, no page errors. Screenshots were viewed.
- A first launcher seed failed on `DuplicateSubmissionError` because it created two submissions for the same application; the Milestone 9 one-locked-row rule is active and was not changed (the seed was).

### Defects found and fixed during the work
- The static rule caught the `type` call (above). The history table overflowed at 1280px (fixed in CSS/templates). No defect was found in Milestone 8 or 9 code.

### Observations to record honestly
- Running the Milestone 9 lifespan test before it was isolated created the (empty) tracking tables in the real `data/jobcopilot.sqlite3`; the real start would create them anyway. All tables there have 0 rows.
- Tracking hooks swallow their own failures by design (recorded as `last_error`, shown on the history page); see the SOP for the rationale.

### Milestone 9 safeguards
- Unchanged: the single `.click(` in `submit_executor.py`, the three explicit flags, the binding digest, the atomic claim and partial UNIQUE index, positive-evidence requirement, `submission_unknown` never retried, reconciliation only by the user. The Milestone 9 static and mutation-guarded tests pass unchanged (only the lifespan test gained an isolation line). Tracking never writes `application_submissions`.

### Milestone status
- Milestones 1-9 accepted. **Milestone 10 implemented, awaiting user acceptance.** Milestone 11: NOT authorized, not started.

### Next recommended task
- User review and acceptance of Milestone 10. Do not start Milestone 11 without separate explicit authorization. *(Superseded by the acceptance entry below.)*

## 2026-11-11 - Milestone 10 ACCEPTED by the user (documentation only)

The user formally accepted Milestone 10 - Application Tracking. Documentation-only entry: no application code, tests, database schema or runtime behavior was changed, and no tests or commands were run. The figures below are the ones recorded in the Milestone 10 entry above.

- **Implementation summary (preserved):** persisted application runs and an append-only event log (`application_runs`, `application_run_events`), restart recovery to `interrupted`, local history and detail screens (`GET /applications`, `GET /applications/{run_id}`), user-reported outcome kept separate from technical state (`POST /applications/{run_id}/report`), review of failed/blocked/cancelled/incomplete/interrupted/unknown runs, observe-only hooks into the Milestone 8 and 9 services. SOP: `architecture/application-tracking.md`.
- **Test results (preserved):** full regression 460 passed, 1 known warning (Starlette TestClient deprecation); 29 new tests in `tests/test_application_tracking.py`. Headless UI verification of the real app with synthetic data: 16/16.
- **Limitations (preserved):** runs are recorded only from the start of controlled filling; `filled`/`partially_filled` keep their last known state after a restart; an unknown outcome from a previous process can be reconciled only while the Milestone 9 in-memory view exists, otherwise the user records their report; tracking failures never stop a fill or submission and are shown as a banner; company/title come from the Greenhouse title pattern; no live Greenhouse run was done for this milestone; the real `data/jobcopilot.sqlite3` gained empty tracking tables (0 rows). Full list in the SOP and in the Milestone 10 entry above.
- **Milestone status:** Milestones 1-10 ACCEPTED. **Milestone 11 - Reliability and V1 Acceptance: NOT AUTHORIZED and NOT STARTED.**
- **Files changed:** `CHATGPT_HANDOFF.md`, `task_plan.md`, `progress.md`, `findings.md` (status text only).
- **Next:** none authorized. Milestone 11 requires separate explicit user authorization.

## 2026-11-12 - Milestone 11: Reliability and V1 Acceptance (explicitly authorized by the user on 2026-11-11; IMPLEMENTED; awaiting acceptance)

Authorized: Milestone 11 only (validation and release readiness; no features, frameworks, providers or redesign). Amendment recorded in `BLAST.md` §15.

### Review performed first
Read in full: `BLAST.md`, `task_plan.md`, `findings.md`, `progress.md`, `CLAUDE.md`, `CHATGPT_HANDOFF.md`, every `architecture/*.md`, `app/main.py`, and the implementation and test harnesses of all nine packages (browser session, job intelligence, candidate profile, form discovery, field mapping, mapping review, execution, submission, tracking), the templates and the test modules. Reported before coding: code matched the SOPs; only status text was stale (README "never submits", public navigation "unverified", CLAUDE.md M10 status); reliability gaps identified: closed browser window, shutdown failure, real navigation timeout, worker timeouts, hard process kill, persisted `submission_unknown` after restart, wizard/iframe/custom-control/invisible-CAPTCHA/network-failure cases.

### Files created
- `tests/test_reliability.py` (18 tests; real Chromium on synthetic pages, local receiver, no network).
- `.tmp/m11_kill_check.py` (hard-kill cleanup check), `.tmp/live_m11_e2e.py` (supervised live journey driver), `.tmp/live_m11_e2e_result.txt`, `.tmp/m11_full_regression_1.txt`, `.tmp/m11_full_regression_final.txt` (not in version control).

### Files modified (code; smallest corrections, documented in the SOPs)
- `app/application_execution/browser_worker.py`: pending-call counter; `probe()` runs a read-only check only while idle, otherwise returns `None`.
- `app/application_execution/service.py`: `_Operation.live_page`; `_page_alive()` (worker open and page answers `is_closed()` + `title()`; a page that does not answer releases the worker; a probe timeout counts as in use); `_require_browser()` in `view()`/`confirm()` for the pre-fill states → `failed` / `browser_closed`; `handoff()` and `browser_open()` use the probe; views report `browser_open` from it; a worker timeout sets the cancel flag and a preview built by an overrunning verification is discarded; an extra cancel check before planning. Fill, read-back and the never-submits rules unchanged.
- `app/application_submission/service.py`: `_restore()` rehydrates a persisted **terminal** row read-only when an id is not in memory, so `view`/`cancel`/`reconcile` work after a restart; `confirm` is refused by the state guard; the click, claim, evidence and lock code is untouched.
- `app/application_tracking/models.py`: `TRANSITIONS["interrupted"] = {"submitted", "not_submitted"}`; `interrupted` removed from `TERMINAL_STATES`. `app/application_tracking/service.py`: `RunDetail.terminal` computed (interrupted is final unless a `submission_unknown` row awaits reconciliation). Templates `history.html`, `detail.html`: the unknown-outcome text links to `/submissions/{id}`.
- Docs: `README.md` (rewritten), `BLAST.md` (§15, §9 ticks, §4.1), `architecture/{application-execution,application-submission,application-tracking,application-lifecycle,browser-and-form-discovery,job-intelligence,system-overview}.md`, `task_plan.md`, `findings.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`, this file.

### Commands run and results
- `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0 (before and after every change).
- M11.1 baseline, before any change: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` → **460 passed, 1 warning in 360.65s (0:06:00)**, exit 0; no skipped, xfailed or environment-dependent tests; the only warning is the known `StarletteDeprecationWarning` (httpx TestClient); slowest test `test_a_worker_timeout_after_the_claim_is_unknown_and_a_late_step_cannot_click` 31.9 s (a deliberate timeout test, not flaky). Output: `.tmp/m11_full_regression_1.txt`.
- Closed-window probe (scratch script, Chromium asked to close itself via CDP at three stages): A preview open → confirm `failed`/`browser_error`, 0 filled; B completed fill → prepare `blocked`/`live_inspection_failed`; C final review → confirm `blocked`/`live_inspection_failed`, row `blocked`, 0 POSTs; `browser_open` **true in all three** → defect confirmed and corrected.
- `pytest -q tests/test_reliability.py` → first run `1 failed, 17 passed` (a preview attached to an operation that had already failed on a verification timeout; corrected in the service), then green.
- `pytest -q tests/test_reliability.py tests/test_application_tracking.py tests/test_application_submission.py tests/test_application_execution.py` → `1 failed, 188 passed in 302.46s`: the accepted tracking test expects an `interrupted` run with nothing pending to read "(final for this run)"; corrected by computing `terminal` precisely (no assertion weakened), then a template phrase my link had split was restored; `pytest -q tests/test_application_tracking.py tests/test_reliability.py` → **47 passed, 1 warning in 65.84s**.
- `.\.venv\Scripts\python.exe .tmp\m11_kill_check.py` → `chromium processes before=0 during=4 after=0 (settled after 0s)`, exit 0 (first version counted 0 during because headless Chromium is `chrome-headless-shell.exe`; the filter was corrected).
- `.\.venv\Scripts\python.exe .tmp\live_m11_e2e.py` (supervised, headed, secondary page `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`, synthetic profile "Alex Example", temporary stores, click hard-disabled, real routes and pages through `TestClient` with the lifespan): first run 15/16 steps (step 5 failed only because the driver had not pointed the mapping endpoint at the synthetic profile; the driver then crashed on temp-folder cleanup from an unclosed SQLite handle, losing the per-step facts); driver corrected and the same procedure run once more → **18/18 steps passed**, exit 0. Facts: `POST /jobs` 201 `partial` (title only); discovery `partial`, 48 controls, 13/0/11/24/0, warnings `captcha_present_invisible` + `iframes_not_inspected`; mapping 3 matched / 4 manual / 6 unmapped / 1 restricted / 10 unsupported; approval Email, Phone, LinkedIn Profile; preview will fill those three, restricted "Do you have the right to work in India?"; fill `completed`, 3/3 `filled_verified`, `all_attempted_verified` true; final review `awaiting_final_confirmation`, company Guidepoint, one native "Submit application" control, 3 verified, resume "not uploaded by JobCopilot", 14 unresolved required fields; confirmation refusals 409/409/409 (no flags, no attestation, wrong digest), row `awaiting_final_confirmation` with no attempt time; cancel → `cancelled`, browser released; history run `submission_cancelled`, technical `cancelled`, linked to the job record; user report `reported_not_submitted` with the technical state unchanged; timeline `approved → page_verification → awaiting_fill_confirmation → filling → verification → filled → submission_review → awaiting_final_confirmation → submission_cancelled`; no candidate value in the pages or the temporary database; `data/jobcopilot.sqlite3` untouched (mtime 2026-11-11 00:24, 0 rows). **Nothing was submitted and no click was attempted.** Output: `.tmp/live_m11_e2e_result.txt`.
- Final full regression after all changes: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` → **478 passed, 1 warning in 451.94s (0:07:31)**, exit 0 (460 before + 18 new); no failures, skips or xfails; the one warning is the known Starlette TestClient deprecation. Output: `.tmp/m11_full_regression_final.txt`. `compileall -q app` exit 0.

### Defects found and corrected
1. Closed browser window reported as open (Milestone 8 view/handoff) - corrected with the idle-time liveness probe and the `browser_closed` reason.
2. Persisted `submission_unknown` unreachable after a restart, locking the application for ever (Milestone 9 in-memory-only lookup) - corrected by restoring terminal rows read-only, with the Milestone 10 `interrupted → submitted | not_submitted` transition and history links.
Not corrected, documented: a store failure after a confirmed click leaves the row `submitting` until the next start (fail closed); worker timeouts remain fixed at 120 s / 300 s; the retention process is not implemented because nothing exists to delete.

### Milestone 9 and 10 safeguards
- Unchanged: the single `.click(` in `submit_executor.py`, three explicit flags, binding digest, atomic claim and partial UNIQUE index, positive-evidence requirement, `submission_unknown` never retried, user-only reconciliation; technical state and the user's report stay in separate columns written by separate statements. The Milestone 9 static tests and all Milestone 8/9/10 suites pass unchanged except the one tracking expectation discussed above, which was satisfied by a more precise `terminal` flag rather than by editing the test.

### Milestone status
- Milestones 1-10 accepted. **Milestone 11 implemented; V1 presented for the user's acceptance.** No real employer application has been submitted at any point.

### Next recommended task
- The user's review and formal acceptance (or rejection) of Milestone 11 and V1. No further milestone exists in the V1 plan; anything beyond needs separate explicit authorization.

## 2026-11-12 - Milestone 11 and JobCopilot V1 ACCEPTED by the user (documentation only)

- **Task:** record the user's formal acceptance of Milestone 11 - Reliability and V1 Acceptance, dated 2026-11-12, and synchronize the project records.
- **Milestone status:** **Milestones 1-11 are formally ACCEPTED. JobCopilot V1 is ACCEPTED.** No further milestone exists in the V1 plan; any further work needs separate explicit user authorization.
- **Accepted evidence (preserved from the Milestone 11 entry above, not re-run for this record):**
  - Final full regression: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` -> **478 passed, 1 warning in 451.94s (0:07:31)**, exit 0; the one warning is the known Starlette TestClient deprecation; no failures, skips or xfails. Output: `.tmp/m11_full_regression_final.txt`.
  - Compilation: `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - Supervised end-to-end validation: `.\.venv\Scripts\python.exe .tmp\live_m11_e2e.py` -> **18/18 steps passed**, synthetic profile "Alex Example", temporary stores, click hard-disabled; **no actual Submit click; nothing submitted.** Output: `.tmp/live_m11_e2e_result.txt`.
- **Limitations and open items:** all known limitations and unresolved observations from the Milestone 11 handoff (worker timeouts 120 s / 300 s; store failure after the click fail-closed via the next start; small confirmation vocabulary; real Greenhouse confirmation page and `submission_unknown` unobserved live; best-effort job extraction; manual handling of comboboxes, date-year, custom and iframe controls and wizards; no retention process; `.tmp/` evidence files; stale `%TEMP%` Playwright profiles; four stray `python` processes) are retained and remain open; none was waived by the acceptance.
- **No real employer application has been submitted at any point.**
- **Files changed:** `CHATGPT_HANDOFF.md` (acceptance update and closing status section), `task_plan.md` (status line, Milestone 11 heading and acceptance checkbox), `findings.md` (dated acceptance note), `BLAST.md` (dated acceptance notes in §9 and §15), `progress.md` (this entry). Status text only.
- **Commands run:** none (no tests or compilation re-run; documentation-only change).
- **Not changed:** application code, tests, database schema, dependencies, runtime behavior. No new feature or additional work started.
- **Next:** none authorized.

## 2026-11-17 - First/last name mapping (user-authorized change after V1 acceptance)

- **Task:** the user asked that First Name / Last Name not be held back as manual fields and be allowed to map ("Do not put first name and last name in restricted field. Allow them"). Trigger: the user's profile used `first_name`/`last_name`, which the schema rejected (`extra_forbidden`), so `/reviews/new` failed with "The candidate profile could not be read or is invalid".
- **Changes:**
  - `app/candidate_profile/models.py`: optional `personal_information.first_name` and `last_name` (ShortText, unknown keys still rejected).
  - `app/field_mapping/aliases.py`: targets `first_name` (First Name; aliases Given Name, Legal First Name) and `last_name` (Last Name; aliases Family Name, Surname, Legal Last Name), text controls only. `SCHEMA_GAP_LABELS` now holds only Preferred First Name / Preferred Name. The mapping-rules version changes automatically, so reviews started before the change are invalidated.
  - The name is never split from `full_name`: an empty `first_name`/`last_name` gives `manual_required` (`missing_value`).
  - `tests/test_field_mapping.py`: replaced the schema-gap test with three tests (maps from own fields; never split from full_name; preferred first name stays manual).
  - `candidate_data/profile.example.yaml` placeholders; `architecture/field-mapping.md`, `README.md`, `CLAUDE.md`, `findings.md`, `CHATGPT_HANDOFF.md` synchronized.
- **Commands run:**
  - `.\.venv\Scripts\python.exe -m pytest -q tests/test_field_mapping.py tests/test_candidate_profile.py tests/test_mapping_review.py` -> 218 passed, 1 warning.
  - `.\.venv\Scripts\python.exe -m pytest -q` -> **480 passed, 1 warning in 235.97s** (478 before; net +2 tests).
  - Profile validation script (prints error locations only, no values) -> the user's `profile.yaml` is valid.
- **Not changed:** restricted-field rules, fill/submission behavior, database schema, dependencies.
- **Limitations:** no live Greenhouse run after this change.
- **Next:** none authorized beyond the user's current supervised run.

## 2026-11-17 - Manual file attachments tolerated at final submission inspection (user-authorized correction)

- **Task:** the user's live run (`https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002`, run `run_c1a552c1912347cfa19c30d103a426e3`) was blocked three times at `POST /submissions` with only `fields_removed`. Diagnosis: Greenhouse removes the `<input type=file>` after the user attaches a file and shows an informational chip/"Remove" button, so a correct manual upload looked like a removed field. The user chose to fix it ("option 2"). Nothing was submitted; attempt time null on all three rows.
- **Changes:**
  - `app/application_execution/page_verifier.py`: `compare_structure(..., tolerate_removed_files=False, operated_ids=None)`; with the flag, a removed reviewed `file` field that is not an operation target, not sensitive and not restricted goes to `removed_files` instead of a problem; `removed_labels` / `added_labels` (label + control type only); `page_fingerprint(report, removed_files=None)`. Defaults unchanged, so Milestone 8 behaviour is unchanged.
  - `app/application_submission/inspection.py`: passes the flag and the operated ids; fingerprint over live + tolerated fields; each tolerated field appended to the unresolved list with reason `file_attached_by_you` (required or not), attestation-only; block message names the changed fields.
  - `app/application_submission/service.py`: resume status says which file fields were attached by the user and not inspected. `app/application_submission/models.py`: reason comment.
  - `tests/test_application_submission.py`: 8 new tests (tolerated and attested then submitted once; JobCopilot-uploaded file disappearing still blocks; other removal blocks and is named; added field not excused; attach/detach after preview invalidates the confirmation (2 cases); Milestone 8 comparison never tolerates); one existing test also asserts the named message.
  - Docs: `architecture/application-submission.md`, `findings.md`, `task_plan.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`, this file.
- **Commands run:**
  - `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - `pytest -q -p no:cacheprovider tests/test_application_submission.py -k "attach or removed or tolerat or structure"` -> first run 1 failed, 7 passed (the test wrongly assumed `why` was not approved; assertion corrected to also expect `approved_field_missing`), then green.
  - `pytest -q -p no:cacheprovider tests/test_application_submission.py tests/test_application_execution.py tests/test_reliability.py` -> **167 passed, 1 warning in 410.11s**.
  - `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` -> **487 passed, 1 warning in 289.32s** (480 before + 7 net new test functions / 8 cases). Output: `.tmp/full_regression_file_tolerance.txt`.
- **Limitations:** the live cause is inferred from the reason codes, not observed in the DOM; no live run after the change. A resume uploaded by JobCopilot whose input the portal later replaces still blocks. The running server must be restarted to load the change (this closes the current window).
- **Not changed:** the single click, three flags, binding digest, claim/lock, evidence, never-retry, restricted rules, Milestone 8 comparisons, schema, dependencies.
- **Next:** the user's supervised live re-check and acceptance of this correction.

## 2026-11-22 - V2 Workday support PROPOSED (documentation only; awaiting user approval)

- **Task:** the user asked to move to Workday applications (most of their applications use Workday) and chose to build Workday support into JobCopilot rather than use a separate tool. Workday conflicts with three V1 out-of-scope items (account/sign-in, multi-page wizards, custom controls) and adds an ATS provider, so a constitution amendment is drafted first.
- **Changes:** `BLAST.md` §16 (PROPOSED amendment: manual sign-in in JobCopilot's own non-persistent window, scan-the-current-page trigger, one wizard page at a time, JobCopilot never clicks Next/Save/Add/Submit on Workday, Workday submission manual in V2, restricted rules unchanged); `task_plan.md` (proposed Milestones 12-16, all unchecked); `CLAUDE.md` and `CHATGPT_HANDOFF.md` (status line); this entry.
- **Commands run:** none (no code, tests or compilation; documentation only).
- **Not changed:** application code, tests, schema, dependencies, Greenhouse behavior.
- **Open item:** Workday DOM details are not verified; Milestone 12 (supervised read-only reconnaissance) exists to observe them before any adapter code.
- **Next:** the user's approval, amendment or rejection of `BLAST.md` §16, then (if approved) authorization of Milestone 12.

## 2026-11-22 - Saved custom answers added to the V2 proposal (documentation only)

- **Task:** the user asked that custom questions and answers be saved and reused whenever a similar question is asked, checked by the user on the final page before submitting. User decisions: saved answers (exact and similar matches) fill **without** an approval click, with the final check before Submit as the review; this comes **after** Workday.
- **Changes:** `BLAST.md` §16 item 7 (proposed narrowing of invariant 2 for user-saved verified answers only, with safety floors); `task_plan.md` proposed Milestone 17; this entry.
- **Commands run:** none (documentation only).
- **Current code fact:** exact-match reuse of verified `reusable_answers` already exists (`app/field_mapping/mapper.py` `_map_reusable_answer`); answers can only be added by editing `profile.yaml`; review corrections are never saved.
- **Next:** the user's decision on `BLAST.md` §16 (items 1-7), then authorization of Milestone 12.

## 2026-11-22 - Restricted-question list switched off (user-authorized code change)

- **Task:** the user asked to switch off the never-fill (restricted) list; they will reduce it to a handful of categories and reactivate it later.
- **Changes:** `app/field_mapping/safety_rules.py` (`RESTRICTED_QUESTIONS_ENABLED = False`, `active_rules()`; credential rule always on); `app/mapping_review/digest.py` (switch included in the mapping-rules version); `tests/conftest.py` (new; existing suites run with the full list on, marker `shipped_safety_rules` opts out); `tests/test_restricted_switch.py` (new, 20 tests on the shipped setting); `architecture/field-mapping.md`, `findings.md`, `BLAST.md` §17, `CLAUDE.md`, `CHATGPT_HANDOFF.md`, this entry.
- **Commands run:**
  - `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - `pytest -q -p no:cacheprovider tests/test_restricted_switch.py tests/test_field_mapping.py tests/test_mapping_review.py` -> 1 failed, 229 passed (my new test used a non-existent control type `password`; corrected to `text` + sensitive), then `tests/test_restricted_switch.py` -> 20 passed.
  - `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` -> **507 passed, 1 warning in 252.87s** (487 before + 20 new).
- **Not changed:** credential/password/OTP handling, forbidden mapping sources, fill and submission rules, schema, dependencies.
- **Limitations:** no live run; a running server must be restarted to load the change (open reviews are invalidated by the rules version).
- **Next:** the user's rewritten restricted list (then set the switch back on); BLAST.md §16 decision.

## 2026-11-22 - V2 approved; Milestone 12 (Workday reconnaissance) authorized and started

- **Task:** the user said "Start with V2 Milestone 12". Recorded as approval of `BLAST.md` §16 (items 1-7) and authorization of Milestone 12 only. M12.1-M12.3 need the user present (manual sign-in on real Workday sites); this step prepares the supervised read-only tool.
- **Changes:** `.tmp/workday_recon.py` (new, git-ignored supervised tool; reuses `BrowserSession.open_interactive_page`, `scan_page`, `build_report`; no clicks, typing, navigation after the first URL, value reads, cookies or storage); `BLAST.md` §16 heading and approval line; `task_plan.md` V2 status and M12.0; `findings.md`; `CLAUDE.md`; `CHATGPT_HANDOFF.md`; this entry. No `app/` or test changes.
- **Commands run:**
  - Synthetic leak check (scratchpad script, headless, `data:` page with planted values in a text input, textarea, checked checkbox, three dropdown-style buttons incl. a self-referencing `aria-labelledby`, and a combobox): first run showed two problems, the synthetic URL (contains the HTML; real URLs are query-stripped) and, by inspection, unredacted Milestone 5 labels for buttons/comboboxes; corrected; second run: `LEAKS: none`, navigation caption "Save and Continue" kept.
  - `.\.venv\Scripts\python.exe -m py_compile .tmp/workday_recon.py` -> ok; `--help` -> prints usage.
  - Full regression not run: no application code or test changed.
- **Limitations:** no live Workday run; Workday DOM facts unverified; Workday may render parts of the wizard in shadow DOM or iframes (counted, not scanned).
- **Next:** the user's supervised run of the tool on 1-2 Workday postings (M12.1), then fixtures and `architecture/workday.md` (M12.2-M12.3).

## 2026-11-22 - M12.1 supervised Mavenir session started

- **Task:** the user requested M12.1 and supplied the Mavenir Workday posting `R0016290-1`. Scope is supervised read-only reconnaissance; the user performs sign-in and page navigation.
- **Changes:** status only in `task_plan.md`, `CHATGPT_HANDOFF.md`, and this log. No application code, tests, schema, dependencies, or fixtures changed.
- **Verification:** `.\.venv\Scripts\python.exe -m py_compile .tmp/workday_recon.py` and `.\.venv\Scripts\python.exe .tmp/workday_recon.py --help` both exited 0. Launched `.\.venv\Scripts\python.exe -u .tmp/workday_recon.py 'https://mavenir.wd1.myworkdayjobs.com/Mavenir_Careers/job/Bangalore-India/Senior-Member-of-Technical-Staff---III--Testing---Validation_R0016290-1?source=Linkedin' --site mavenir`. The sandboxed attempt failed with `BrowserNavigationError` caused by `net::ERR_NETWORK_ACCESS_DENIED`; the approved network-enabled launch reached the interactive snapshot prompt.
- **Session output:** `.tmp/workday_recon/mavenir-20261122-210143/`. No snapshot captured yet; awaiting manual sign-in and the user's page-ready signal. Browser state remains non-persistent.
- **Limitations / next:** M12.1 is in progress, not complete. No signed-in Workday DOM observation yet. No regression run because application code and tests are unchanged. M12.2–M12.3 have not started in this session.

### M12.1 first user-triggered snapshot

- The user replied "ready". Sent `first-application-page` to the running recon tool; saved `.tmp/workday_recon/mavenir-20261122-210143/01-first-application-page.json`.
- Observed the "Start Your Application" chooser, not the application form: 71 structural elements; zero password inputs, file inputs, forms, and open shadow roots; one uninspected LinkedIn iframe. Milestone 5 result: `failed`, 10 informational controls, `no_form_controls` / `iframes_not_inspected`.
- Asked the user to choose Apply Manually, sign in if needed, and signal when application fields appear. No automated click, fill, upload, or navigation occurred. M12.1 remains in progress. Updated `findings.md`, `task_plan.md`, and the handoff with the limited live evidence; no fixtures/SOP or application changes.

### M12.1 completed on one Workday employer site

- The user confirmed "Application fields are visible; ready to scan". Sent `my-information` to the recon process; saved `02-my-information.json`. Read-only inspection confirmed My Information, step 1 of 5: 149 structural elements; 14 supported, 4 ambiguous, 1 unsupported, 12 informational by the existing scanner; `partial` / `no_form_element`; zero password inputs and iframes. No credential entry or login gate was observed. This satisfies the one-site M12.1 session; it does not verify later wizard pages or fill support.
- **Correction:** an accessibility instruction included a selected dropdown answer. Removed the instruction text from the saved JSON (one record removed from snapshot 02; none from snapshot 01). Tightened `.tmp/workday_recon.py` to omit instruction/error text and remove instruction/error descendants from label/heading extraction. Added `.tmp/workday_recon_privacy_check.py` with synthetic planted values; no application code/tests/schema/dependency changes.
- **Verification:** `.\.venv\Scripts\python.exe .tmp/workday_recon_privacy_check.py` -> `PASS: 8 synthetic value markers absent; heading, field label and navigation retained`; `.\.venv\Scripts\python.exe -m py_compile .tmp/workday_recon.py` -> exit 0. Full app regression not run: app code and tests unchanged. Corrected tool has not been re-run on the live page.
- Updated `task_plan.md`, `findings.md`, and `CHATGPT_HANDOFF.md`. M12.1 checked complete; M12.2 and M12.3 remain unchecked and unstarted. Browser left open for the user; existing process uses the older loaded script and must not capture more snapshots. A future live scan needs the corrected script in a fresh process (which will require manual sign-in again). No automated clicks/fill/upload/submission occurred.
# 2026-11-23 - M12.2 started; remaining-page capture pending

- Authorization: user requested "Start with M12.2", then chose "Capture remaining pages with me".
- Created `tests/fixtures/workday/README.md`, `application-chooser.html`, `my-information.html`: verified facts from the two M12.1 captures and hand-written sanitized structural subsets. No `app/`, schema or dependency changes. M12.3 not started.
- Verification: `.\.venv\Scripts\python.exe .tmp\workday_recon_privacy_check.py` -> exit 0, `PASS: 8 synthetic value markers absent; heading, field label and navigation retained`.
- Verification: PowerShell Python here-string piped to `.\.venv\Scripts\python.exe -` loaded each HTML fixture in local Chromium, asserted no forms/nonempty text values/checked or selected attributes/remote resources/password or file inputs, and ran corrected `recon._snapshot(page)` -> exit 0, both PASS; chooser discovery `failed` (no form controls), My Information `partial`. No regression suite run: application behavior unchanged.
- Live command: `.\.venv\Scripts\python.exe .tmp\workday_recon.py 'https://mavenir.wd1.myworkdayjobs.com/Mavenir_Careers/job/Bangalore-India/Senior-Member-of-Technical-Staff---III--Testing---Validation_R0016290-1' --site mavenir-m12-2`. Sandboxed launch -> exit 1, `ERR_NETWORK_ACCESS_DENIED`; authorized network-enabled launch -> browser opened, waiting at snapshot prompt. Output directory `.tmp/workday_recon/mavenir-m12-2-20261123-085753/`; no new snapshot yet.
- Updated `task_plan.md`, `findings.md`, `CHATGPT_HANDOFF.md`. M12.2 remains in progress pending supervised remaining-page evidence and fixture review. User alone signs in/navigates; no automated click/fill/upload/submission.

# 2026-11-23 - M12.2 My Experience captured

- User confirmed My Experience ready. Sent `my-experience` + Enter to supervised recon terminal session `59640`; saved `.tmp/workday_recon/mavenir-m12-2-20261123-085753/01-my-experience.json`. Read-only capture; no click/fill/upload. Counts and verified markup in fixture README/findings; no candidate values copied into fixture.
- Added `tests/fixtures/workday/my-experience.html`; updated its README, task plan, findings and handoff. Requested user-only navigation to Application Questions; pending readiness. M12.2 remains in progress, M12.3 unstarted.
- Verification command: PowerShell Python here-string piped to `.\.venv\Scripts\python.exe -`, local Chromium loaded fixture and asserted zero text values, selected/checked attributes or remote resources; exactly six date spinbuttons and one empty file input; corrected `_snapshot` completed without truncation. Exit 0: `PASS: My Experience fixture blank/offline; six date segments, one empty file input; corrected scanner completed: partial`. Application code unchanged; full regression not rerun.

# 2026-11-23 - M12.2 Questions and Disclosures captured; review artifacts prepared

- User confirmed Application Questions ready; sent `application-questions` + Enter to recon session `59640`, saved `02-application-questions.json`. User then confirmed Voluntary Disclosures ready; sent `voluntary-disclosures` + Enter, saved `03-voluntary-disclosures.json`, same fresh output folder. Both read-only captures; no clicks/fills/uploads/submission.
- Added `tests/fixtures/workday/application-questions.html` and `voluntary-disclosures.html`; updated README with page facts, changed/shared URL, precise required evidence, synthetic simplifications and gaps. Five HTML fixtures total. Updated task plan, findings and handoff. No app/schema/dependency changes; M12.3 not started.
- Verification: two PowerShell Python here-strings piped to `.\.venv\Scripts\python.exe -`, each using local Chromium and corrected `_snapshot`. Questions -> exit 0: blank/offline, 3 date segments, 2 representative dropdowns + 2 hidden helpers, partial scan; source also asserted 9 actual question dropdowns. Disclosures -> exit 0: blank/offline, 3 date segments, 2 dropdowns, 1 unchecked required terms checkbox, partial scan. No selected/checked attributes, nonempty answer values or remote resources. Full regression not rerun: application behavior unchanged.
- User reported Review ready without submitting. Computer-use `cua.getState()` located the correct browser; `cua.getApp({windowId:329180})` failed with `window id 329180 no longer belongs to Chrome; current owner is Chrome`; refreshed `cua.listWindows()` and retried once, same error. No UI input. User then reported Back and Submit labels. Review DOM unverified; no Review snapshot/fixture, personal summary not exported to project files. Browser/session left open; no generic Review snapshot should be requested.
- M12.2 evidence/fixtures prepared for review but task remains unchecked pending user review/decision on documented evidence gaps. No sign-in/gate/expiry, dropdown interaction, upload transition, repeated-section action or submission behavior verified. M12.3 remains unstarted.

## 2026-11-23 - M12.2 accepted; M12.3 SOP implemented

- Authorization: user said "M12.2 accepted, start with M12.3". Recorded M12.2 acceptance with all evidence gaps retained. M12.3 is implemented and awaits acceptance; Milestone 12 overall acceptance is pending. M13-M17 remain unauthorized/unstarted.
- Created `architecture/workday.md`: evidence provenance, supervised read-only procedure, privacy correction and no generic Review export, observed page/control markers and required/label evidence, unsupported/unverified behavior, current safety-rule precedence, later milestone boundaries, fixture verification and retention guidance. No new schema/data contract needed.
- Updated `tests/fixtures/workday/README.md`, `task_plan.md`, `CHATGPT_HANDOFF.md`, `architecture/system-overview.md`, `BLAST.md`, `CLAUDE.md` and `findings.md` for acceptance/status/SOP navigation. Historical evidence and unknowns preserved. Added temporary documentation checker `.tmp/check_m12_3_docs.py`.
- Verification: `.\.venv\Scripts\python.exe .tmp\check_m12_3_docs.py` -> exit 0: `PASS: 5 local documentation links; balanced code fences; M12.2/M12.3 complete checkboxes and M13 pending; five fixtures; 12 SOP markers present in fixtures; no invented Review fixture`. Read back changed status/SOP sections; corrected a dash encoding artifact in the plan. This checks implementation checklist status, not user acceptance of M12.3.
- No application code, tests, dependencies, database or profile changes; no new browser capture/action, no fresh claim about the prior session's liveness, no upload or submission. Runtime tests/full regression not rerun because this task changes documentation only.
- Next task: user review/acceptance of M12.3 and Milestone 12. M13 requires separate authorization; no work started there.

## 2026-11-23 - M12.3 and Milestone 12 accepted

- User explicitly stated "Milestone 12 and 12.3 accepted". Recorded both acceptances; prior M12.2 acceptance and all evidence gaps/unsupported behavior retained. M13-M17 remain unauthorized/unstarted.
- Updated current acceptance status in `task_plan.md`, `architecture/workday.md`, `tests/fixtures/workday/README.md`, `architecture/system-overview.md`, `BLAST.md`, `CLAUDE.md`, `CHATGPT_HANDOFF.md`, and `findings.md`; this progress entry records the handoff. No app, tests, schema, dependencies, database, profile or browser changes.
- Verification: `.\.venv\Scripts\python.exe .tmp\check_m12_3_docs.py` -> exit 0: `PASS: 5 local documentation links; balanced code fences; M12.2/M12.3 complete checkboxes and M13 pending; five fixtures; 12 SOP markers present in fixtures; no invented Review fixture`. No runtime regression needed for acceptance-only documentation. Next possible milestone is M13; separate user authorization required before starting.

## 2026-11-23 - Milestone 13 implemented (awaiting user acceptance)

- Authorization: user instructed "Start with Milestone 13" after M12 acceptance.
  Manual sign-in restrictions remain active. No supplied credentials used or saved.
- Added `app/form_discovery/current_page.py`, `browser_service.py`, `routes.py`
  and `app/templates/form_discovery/current.html`. Updated the shared read-only
  DOM probe with explicit Workday mode, app route/lifespan wiring and application
  history navigation. One headed temporary session supports manual sign-in and
  page movement; explicit Scan inspects the original page without navigation,
  reloading or interaction. Repeated scans do not replace the browser.
- Workday provider detection uses hostname boundaries; cross-host changes
  block. Associated question labels exclude selected captions/instructions;
  required evidence and unknown labels remain visible. Custom dropdowns,
  search widgets, segmented dates, uploads and unobserved native selects stay
  unsupported. Unknown providers fail closed. No Workday mapping, filling,
  navigation, submission or profile/database schema changes.
- Added 24 synthetic tests in `tests/test_workday_discovery.py`: accepted fixtures,
  labels/required evidence, privacy sentinels, gates, host changes, Greenhouse
  parity, session ownership, duplicate launch, closed window, transience and UI.
- Verification:
  - `.\.venv\Scripts\python.exe -m pytest tests/test_workday_discovery.py -q`
    -> **24 passed, 1 known warning in 17.02s**, exit 0.
  - `.\.venv\Scripts\python.exe -m pytest -q`
    -> **531 passed, 1 known warning in 437.74s (0:07:17)**, exit 0.
  - `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - `.\.venv\Scripts\python.exe .tmp/check_m13_ui.py` -> exit 0;
    synthetic open/scan/close, label/status/required evidence, table/buttons and
    screenshot checks passed. Visually inspected `.tmp/m13-current-page-synthetic.png`.
- Corrections during verification: initial focused attempts found a synthetic
  route response missing its HTML content type, Playwright's omitted evaluate
  argument producing null in the new boolean expression, and the existing
  no-filesystem-access static check catching a method named `open`. Fixed fixture
  content type, coerced the boolean, named the browser operation `launch`.
  An early full run was interrupted after the scan-contract error surfaced;
  the final full run above passed. Final focused verification also passed after
  URL query removal from retained session metadata and type-hint cleanup.
- Updated README, Workday/browser/system/data-contract SOPs, BLAST, task plan,
  findings, CLAUDE and handoff. Current headers supersede historical M13 gates.
- Limitations: verification is offline/synthetic; no new live Workday login,
  scan or option/date/upload/gate behavior verified. All M12 evidence gaps remain.
  A scan failure releases the session; closing/restarting requires manual login.
- Next task: user review and acceptance of M13. M14-M17 remain unauthorized and
  unstarted; no later milestone was implemented.

## 2026-11-23 - M13 browser opening failure corrected

- User reported that Open discovery browser did not open a page and supplied the
  public Mavenir Workday posting URL. Reproduced HTTP 409 and the generic error.
  A direct headed diagnostic isolated the cause: Chromium launched, then posting
  navigation failed with `ERR_NETWORK_ACCESS_DENIED` under the sandbox-started app.
- The identical URL loaded in an approved network-permitted diagnostic. Restarted
  the verified JobCopilot listener on 127.0.0.1:8000 with network permission.
  PowerShell Stop-Process failed without stopping the old listener; a verified-PID
  Python restart succeeded. Real health and browser Open route both returned 200;
  the Workday browser was left open for manual continuation. No network/security
  settings changed; no credentials used, sign-in, form scan, filling or submission.
- Changed `app/form_discovery/browser_service.py` to report distinct safe browser
  launch/navigation/network-denied errors; raw details remain withheld. Added four
  tests for errors, private-text suppression, cleanup and lock release. Updated
  README recovery, Workday SOP, findings and handoff; scope and M13 gates unchanged.
- `.\.venv\Scripts\python.exe -m pytest tests/test_workday_discovery.py tests/test_form_discovery_service.py -q`
  -> **33 passed, 1 known warning in 26.61s**, exit 0.
- `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
- Full regression was not repeated for this error-message-only correction.
  External verification establishes posting navigation only, not Workday scan,
  authentication or control support. M13 awaits acceptance; M14 remains unstarted.

## 2026-11-23 — Milestone 13 accepted

- The user stated "Milestone accepted" after discussing the Milestone 13 scan
  results. Recorded acceptance in the plan, constitution, SOPs and handoffs.
- The last scanner correction excluded the selected-items display and anonymous
  hidden dropdown helpers. Fixtures confirmed the remaining unsupported widgets
  and verified that a hidden OTP input still blocks discovery.
- `.\.venv\Scripts\python.exe -m pytest tests/test_workday_discovery.py tests/test_form_discovery.py tests/test_form_discovery_service.py -q`
  returned 93 passed, 1 known warning in 39.74s (exit 0) after the scanner correction.
  `.\.venv\Scripts\python.exe -m compileall -q app` returned exit 0. The 531-test
  full regression is the implementation baseline from before the two corrections.
- This acceptance entry changes documentation. The running server was left in
  place, so the scanner correction loads on its next start. Milestone 14 is next
  and requires separate authorization.

## 2026-11-25 — Milestone 14 mapping and per-page review

- Authorization: user instructed "start Milestone 14". Read current controls,
  M12/M13 evidence and Workday/review/mapping SOPs. M15–M17 remain unstarted.
- Code: `app/field_mapping/aliases.py` adds the observed Given Name(s) alias and
  explicit schema-gap explanations. No profile schema or facts are changed.
  `app/form_discovery/{current_page,browser_service,routes}.py` identifies captured
  steps, starts a server-scanned page review and rechecks structure through the
  existing worker. `app/mapping_review/{models,service,routes}.py` adds optional
  page binding/label/freshness validation and `page_changed` invalidation, reusing
  one live review, decisions, signing and expiry. `app/main.py` wires the shared
  service and no-store review responses. Discovery and review templates expose
  the plain-form action and explain per-page scope and manual handling.
- New `tests/test_workday_review.py`: 19 synthetic browser/service/API tests for
  My Information proposals, manual gaps, unsupported controls, no field mutation,
  signed approval/tampering, Workday refusal at Greenhouse execution, stale page,
  gate/URL/structure changes, scan/close/new-review invalidation, deferred steps,
  unbound-report refusal, shipped dormant categories, active restrictions and
  origin refusal. No external request or candidate profile is used.
- Commands/results:
  - `.\.venv\Scripts\python.exe -m pytest tests/test_mapping_review.py tests/test_workday_discovery.py tests/test_field_mapping.py -q -p no:cacheprovider`
    -> **240 passed, 1 known warning in 126.78s**, exit 0.
  - `.\.venv\Scripts\python.exe -m pytest tests/test_workday_review.py -q -x -p no:cacheprovider`
    -> initial run **1 failed** (synthetic profile omitted required schema fields);
    fixed test setup to start from the public example, then **19 passed, 1 known
    warning in 213.98s**, exit 0.
  - `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  - `$env:PYTHONPATH = (Get-Location).Path; .\.venv\Scripts\python.exe .tmp\check_m14_ui.py`
    -> exit 0; offline routes, step label, four approval controls, manual postal
    code and no horizontal overflow at 1280/390px. Both screenshots visually
    inspected (`.tmp/m14-review-{1280,390}.png`); data are synthetic.
  - Full regression `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`
    is in progress; output redirected to `.tmp/m14-regression.txt`. No pass claim
    until completion. A process metadata diagnostic via Get-CimInstance was denied;
    ordinary Get-Process showed the test process continuing to use CPU.
- Documentation: BLAST authorization, task plan, README, Workday/mapping/review/
  browser/data-contract/system SOPs, findings, CLAUDE and ChatGPT handoff updated.
  BLAST §17 supersedes old M14 blanket restricted-page wording: category switch
  remains dormant, credentials remain restricted. My Experience, Self-Identify,
  unknown steps and Review summaries stay manual. Street address/postal code,
  local names and extension have no profile schema facts and stay manual.
- Limits: no new live Workday verification, no filling/upload/navigation/submit,
  no tracking, persistence, dependencies or framework changes. Structure checks
  exclude current values and cannot detect a change reversed between checks.
  The user's running app/browser has not been restarted or closed by this work.
- Next: finish regression, then user review/acceptance of M14; do not start M15.

### Final Milestone 14 verification and handoff

- Full command `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`
  (redirected to `.tmp/m14-regression.txt`) completed with **556 passed, 1 warning
  in 563.52s (0:09:23)**, exit 0. The sole warning is the existing Starlette
  TestClient deprecation. No failures, skipped or xfailed tests were reported.
- Final compilation `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
  The last code edits after the full run started were a return annotation/import
  and a docstring; functional implementation was unchanged.
- Additional TestClient check of the actual app's `GET /reviews/new` -> 200 and
  `Cache-Control: no-store`. Markdown code-fence check across controls/SOPs passed.
  Reviewed changed code/templates, synthetic tests and screenshots; no candidate
  files/facts, credentials, execution/submission behavior or dependencies changed.
- Plan checkboxes and current BLAST/handoff/CLAUDE statuses now mark M14 implemented
  and verified, **awaiting user acceptance**. No live Workday check was performed.
  Next task: user review/acceptance of M14. M15–M17 remain unstarted/unauthorized.

## 2026-11-29 — M16 interim documentation, user requested

- Added Workday tracking persistence, browser hooks, history/report routes and
  templates, focused tests, and the M16 SOP amendment. M16 remains in progress;
  this documentation request does not confirm completion or authorize regression.
- Focused combined discovery/review/fill/static run: 96 passed, 1 known warning
  in 430.52s. M16 tracking run: 11 passed, 1 warning in 95.01s. After timeout
  correction, uncertain-fill and static checks: 23 passed, 1 warning in 8.09s;
  `compileall -q app` passed. Four synthetic desktop/mobile history checks passed.
- Live Mavenir: four reviews in one run; one approved fill preserved all seven
  existing values, zero verified writes. User navigated; no upload or submission.
  Restart recovery was observed; helper window binding failed. Live Review,
  successful new writes and manual submission reporting remain unverified.

## 2026-11-29 — M16 completion confirmed and closure checks

The user stated "milestone completed", authorizing regression and closure records.
Full `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`: 651 passed,
1 failed, 1 known warning in 1027.45s. Existing repository-only SQLite guard failed
on `workday.py`. Moved Workday persistence into `repository.py` and updated
imports in main, browser service, routes, tests and synthetic UI driver; kept the
guard intact. Post-fix guard + M16 tests: 12 passed in 86.24s; application tracking
+ static safety: 51 passed in 38.25s, each with the known warning. Compilation
passed. Exact commands are in the current handoff. No second full run performed.
M16 completion is recorded with live gaps retained; M17 remains unauthorized.

