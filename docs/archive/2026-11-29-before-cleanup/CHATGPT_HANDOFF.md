# ChatGPT Handoff - JobCopilot V1

## Current handoff: M16 completion confirmed (2026-11-29)

This section supersedes older status claims. The user stated "milestone completed"
on 2026-11-29, confirming M16 completion with the documented evidence limits
retained and authorizing full regression and closure records. M15 acceptance is
not recorded; M17 remains unauthorized. Final regression results follow below.

Closure verification (2026-11-29): full command
`.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` returned
651 passed, 1 failed, 1 known warning in 1027.45s. The failure was the existing
guard requiring SQLite imports only in `repository.py`. Corrected by moving
`WorkdayTracking` persistence into that module, keeping Workday event contracts
in `workday.py`, and updating imports; the guard was not weakened.
Post-fix commands (same venv):
- `python -m pytest tests/test_application_tracking.py::test_package_has_no_browser_network_or_background_code_and_sqlite_only_in_repository tests/test_workday_tracking.py -q -x -p no:cacheprovider`: 12 passed, 1 warning in 86.24s.
- `python -m pytest tests/test_application_tracking.py tests/test_workday_static_safety.py -q -x -p no:cacheprovider`: 51 passed, 1 warning in 38.25s.
- `python -m compileall -q app`: exit 0.

No second full-suite run was performed after this persistence-module relocation;
all affected tracking tests and the unchanged architecture guard passed. Do not
describe the original full run as entirely green. The open local server predates
this module relocation and should be restarted before the next working session;
do not close a user-controlled browser merely for documentation.

Implemented: `app/application_tracking/repository.py`, `workday.py` and `workday_routes.py` use
separate SQLite tables for Workday session runs, value-free page events, restart
recovery and a user-reported submission status. Browser service hooks record
reviews and fill attempts; history is linked from existing screens. Workday
navigation and submission remain user-controlled. SOP: `architecture/workday.md`.

Focused verification: `pytest tests/test_workday_tracking.py tests/test_workday_static_safety.py tests/test_workday_fill.py tests/test_workday_review.py tests/test_workday_discovery.py -q -x -p no:cacheprovider`
reported 96 passed, 1 known warning in 430.52s before the final timeout correction.
`pytest tests/test_workday_tracking.py -q -x -p no:cacheprovider` reported 11
passed, 1 warning in 95.01s; after the correction, the uncertain-fill test plus
static safety suite reported 23 passed, 1 warning in 8.09s. `compileall -q app`
passed. Four synthetic desktop/mobile history checks passed with screenshots
inspected. These are focused checks, not a full regression.

Live supervised Mavenir check: user signed in and navigated between My
Information, My Experience, Application Questions and Voluntary Disclosures;
all four reviews appeared in one run. On My Information one explicitly approved
fill attempt preserved seven pre-existing values, resulting in partial status and
zero verified writes. The two salary proposals were not approved by the agent;
no live upload or submission occurred. Nine guard checks passed in the earlier
live session. Restart marked its active run interrupted. A fresh session used
the latest timeout correction, but did not exercise a live timeout. The native
window helper failed with an owner mismatch; the user navigated manually.

Limitations: live successful new writes, Review, an end-to-end journey through
Review, and manual submission reporting are not verified. Test fixtures do not
prove live behavior. The browser/session may still be open; do not scan Review
answers or submit. Completion confirmation does not establish missing live
evidence. Next: await separate authorization before starting M17.

## Current handoff: M15 in progress (2026-11-26)

This section supersedes all older "CURRENT" notes below. User instructions
authorize M15 implementation, M15.2 completion and remaining M15 work. M15 is
not complete/accepted; M14 acceptance is not recorded. M16/M17 remain unstarted.
The user explicitly requested this interim document update. Normally, status
documents and the regression suite wait for their milestone-completion confirmation.
This request does not authorize a regression run or imply completion.

Implemented: current-page approved text filling through `POST /discovery-browser/fill`
in the existing discovery browser, completed signed review plus `confirm_fill=yes`,
one attempt per review, no overwrite, page/expiry checks before writes, immediate
and final read-back, value-free result summary. The request supplies a review id,
never selectors or fill values. Review holds its lock while the consumer acquires
the browser lock; the worker does not call back into the review service. A new
scan/review, changed/gated/closed page or consumed attempt invalidates approval.
Review already scans/maps; separate Scan is now a diagnostic option in the UI.

M15.2 is implemented: `tests/test_workday_static_safety.py` guards the discovery,
review and execution packages. It currently disallows all clicks/keyboard
navigation, not just Next/Save/Add/Submit. Future verified widget actions need
narrowly scoped guard changes that keep navigation/submission forbidden.

Evidence from this conversation (not rerun for this docs update):
- `python -m pytest tests/test_workday_fill.py tests/test_workday_review.py -q -x -p no:cacheprovider`
  (venv): 32 passed, 1 known Starlette warning in 200.58s.
- `python -m pytest tests/test_workday_static_safety.py -q -p no:cacheprovider`:
  17 passed in 0.78s after correcting test-only false positives.
- Latest focused run after timeout hardening:
  `python -m pytest tests/test_workday_fill.py tests/test_workday_static_safety.py -q -x -p no:cacheprovider`:
  32 passed, 1 known warning in 51.20s. `compileall -q app` passed.
- Four synthetic review/result UI checks at 1280/390px passed; desktop review
  and mobile result screenshots were inspected. Files: `.tmp/workday-fill-*.png`.
- `.tmp/check_m15_probe.py` passed synthetic menu/read-back/no-mutation checks;
  `py_compile` passed for `.tmp/m15_verify_session.py` and `.tmp/m15_probe.py`.
No full regression has run for M15. The 572-pass baseline below predates M15.

Live Mavenir verification: the user signed in/navigated and signaled readiness.
Only read-only captures ran. My Information has no password/date/upload controls
or iframes. Phone Device Type opens a button-linked listbox via `aria-controls`:
four enabled options, one disabled placeholder. User reported selecting an option;
the next capture shows the listbox removed/menu closed. Captions and option text
were redacted by the old recorder, so exact choice and read-back are unverified.
No live automated fill, option selection, upload, navigation or submission occurred.

Private structural evidence: `.tmp/workday_recon/mavenir-m15-20261126-070029/`
contains `01-my-information-m15.json`, `02-phone-device-menu-m15.json` and
`03-phone-device-selected-m15.json`. These are not full DOM fixtures or evidence
of working automated dropdown selection. Do not copy candidate data into docs.

Last observed sessions (not rechecked during this docs-only update): old recorder
terminal 87130; improved verification launcher terminal 13161, opened at the same
Mavenir posting and waiting at `scan / menu / selection / q`. User was asked to
sign in in the NEW Chromium window, reach My Information, open Phone Device Type,
then reply **"new menu ready"**. No readiness for the new window has been received.
Do not send scan/menu commands before that signal. The launcher reloads local
probe code per command while preserving its temporary browser session. It is
currently read-only and supports only My Information/Phone Device Type; it does
not implement date/upload checks yet. Option labels stay in process memory;
selection checks emit booleans only. Do not use a generic Review-summary capture.

Blockers/next work: verify dropdown choice discovery and read-back in the new
session; implement/verify field-scoped dropdown/date handling and separately
confirmed resume upload. Never overwrite, guess an answer, click Next/Save/Add/
Submit, or start repeatable experience/education work. Keep Greenhouse unchanged.
The app server was not restarted to load M15 changes; the verification launchers
are separate sessions, not an end-to-end verification of the running app.
Initial network-denied launch was followed by a successful network-permitted
launch. Native computer-use attachment failed even after a refreshed retry
(`no longer belongs to Chrome; current owner is Chrome`); the alternate browser
host was unavailable and native binding also failed. Use the working Python
probe rather than repeating that failed attachment approach.

**CURRENT 2026-11-26 — Supplied profile enrichment implemented and verified.**
User requested "Use the attached profile and map the pending items".
The original legacy source is unchanged. Private `candidate_data/profile.yaml`
gained 3 explicit address facts and 3 reusable answers, with 0 conflicts; all
previous facts/answers preserved. New optional Location address/postal fields and
exact Workday salary-expectation alias resolve supported missing proposals.
The added answers are one human-authored bank entry, current salary (amount and
currency; no period assumed) and explicit relocation preference. Human provenance
is respected; unknown/AI answers remain unverified. Nothing filled/submitted.
M14 acceptance and M15–M17 gates are unchanged. App/browser was not restarted.
Earlier dated address-schema-gap wording is historical; latest SOPs supersede it.

Final verification: `python -m pytest -q -p no:cacheprovider` (venv) -> **572 passed,
1 known Starlette warning in 866.12s (0:14:26)**, exit 0; compilation exit 0.
Focused source/profile/mapping suite: 158 passed; the 2 new Workday integrations
also passed directly and in the full suite. Actual private profile checked through
offline fixtures: **7 My Information proposals** (first/last name, phone, city,
address lines 1–2, postal code), **2 Questions proposals** (current/expected salary).
Every browser input stayed blank. Current expected-salary preference contains
the source minimum/target/currency and was retained; relocation also agrees.
No live Workday check or browser fill/upload/navigation/submission was done.
Remaining missing or unsupported/deferred fields stay manual. Restart the app
when ready to load updated models/mappings; doing so loses its temporary sign-in.
Next task: user reviews new proposals / M14 acceptance, not M15 implementation.

**CURRENT 2026-11-25 — Milestone 14 implemented and verified, awaiting user
acceptance.** The user's instruction was "start Milestone 14". Current Workday
My Information, Application Questions and captured Voluntary Disclosures steps
can start the shared mapping/signed review via `POST /discovery-browser/review`.
The user still navigates manually. Reviews bind the safe URLs, fixed step marker,
structure and browser revision; every operation rechecks freshness and discards
stale approval. Generic unbound Workday reviews are refused. Existing Greenhouse
execution still rejects Workday artifacts. Added Given Name(s) alias; street address,
postal code/local names/extension stay manual because the profile has no facts.
Question categories remain dormant per BLAST §17; credentials always restricted.
No Workday filling/upload/navigation/submission or M15–M17 work was started.

Verification: existing focused tests 240 passed/1 known warning; new M14
tests 19 passed/1 warning; compilation exit 0; synthetic UI passed at 1280/390px,
screenshots inspected. Final full regression `python -m pytest -q -p no:cacheprovider`
(venv Python) returned **556 passed, 1 known warning in 563.52s (0:09:23)**, exit 0.
The warning is the existing Starlette TestClient deprecation. Real app `/reviews/new`
also verified `Cache-Control: no-store`. Next task: user review/acceptance of M14 only.
No live Workday or candidate-data run. Existing running app was not restarted.
All M12/M13 evidence gaps remain. Older status notes below are historical.

**CURRENT 2026-11-23 — Milestone 13 accepted.** The user accepted read-only
current-page discovery and Workday detection. They reported seeing fields in the
scan. The follow-up correction removes hidden dropdown helpers and selected-items
displays from the field list. It passed 93 focused discovery tests with 1 known
warning in 39.74s, and compilation passed. The correction takes effect on server
restart. The earlier full regression of 531 passed predates both follow-up
corrections. Workday custom controls retain their documented limitations.
Milestone 14 is next and requires separate authorization. Older statuses below
record the state at the time of each entry.

**M13 runtime correction, 2026-11-23:** the sandbox-started app failed to open the
supplied public Workday posting with `ERR_NETWORK_ACCESS_DENIED`. Chromium itself
launched; navigation failed and the failed session was closed. Network-permitted
diagnostic navigation succeeded. Restarted the verified local server on port 8000
with network permission; health and its real Open route now return 200. Discovery
browser left open for manual continuation. No sign-in, form scan, fill, credential
entry or submission was performed. Added safe launch/navigation/network-denied UI
errors and four tests. Focused discovery/service checks: 33 passed, 1 known warning
in 26.61s; compileall exit 0. Full-suite result below predates this error-message
correction and was not rerun. M13 still awaits acceptance; M14 remains unstarted.

**CURRENT 2026-11-23 - M13 IMPLEMENTED, awaiting user acceptance.**
The user authorized Milestone 13 after accepting Milestone 12. New current-page
discovery screen at `/discovery-browser`: open one fresh headed browser, sign in
and navigate manually, scan the existing page without navigation, close to discard
the temporary session. Workday host detection and conservative control discovery
are behind the adapter; no mapping/filling or Workday navigation/submission.
No supplied credentials are used or saved. See `architecture/workday.md` for the
current behavior and M12 evidence gaps. M14-M17 remain unauthorized/unstarted.
Older M13-unauthorized paragraphs below are historical.
Verification: `.\.venv\Scripts\python.exe -m pytest -q` -> 531 passed, 1 known
Starlette warning in 437.74s; focused `tests/test_workday_discovery.py -q` ->
24 passed, 1 warning in 17.02s; compileall exit 0; `.tmp/check_m13_ui.py` passed
synthetic open/scan/close checks and screenshot `.tmp/m13-current-page-synthetic.png`
was visually inspected. No new live Workday scan, login or interaction evidence.
Next task: user review/acceptance of M13 only. M14 requires separate authorization.

**CURRENT 2026-11-23 — M12.3 and Milestone 12 overall ACCEPTED.**
The user explicitly accepted both after accepting M12.2. The accepted SOP is
`architecture/workday.md`; five blank fixtures and their facts record remain in
`tests/fixtures/workday/`. All documented evidence gaps and unsupported behavior
are retained. Acceptance does not establish Workday runtime support or verify
Review DOM, authentication/gates, dropdown/date interaction, upload transitions,
repeatable actions or submission. This record changes documentation only; no
browser or application action. M13–M17 remain unauthorized and unstarted. Earlier
pending-acceptance statuses below are historical and superseded by this update.

**CURRENT 2026-11-23 — M12.2 ACCEPTED; M12.3 IMPLEMENTED, awaiting acceptance.**
The user's instruction "M12.2 accepted, start with M12.3" accepts the facts and
five fixtures with all documented evidence gaps retained, and authorizes M12.3
only. Created `architecture/workday.md`: supervised read-only procedure, evidence
provenance, observed page/control patterns, privacy correction, unsupported and
unverified behavior, current credential/question-rule distinction, and boundaries
for later milestones. Updated the fixture README, plan, system overview, BLAST,
CLAUDE, findings and progress. This documentation update performs no browser
action and changes no app code, tests, schema, dependencies or data contracts.
Review DOM, sign-in/gates, interactions and upload transitions remain unverified.
Prior browser/session-open notes are last-known observations, not rechecked here;
do not send a generic Review snapshot. Milestone 12 overall acceptance is pending.
**M13–M17 remain unauthorized and unstarted.** Older status paragraphs below are
historical and superseded where they conflict with this update.

**Latest M12.2 update, 2026-11-23 (supersedes pending-page notes below):**
Application Questions and Voluntary Disclosures captured after user readiness,
files `02-application-questions.json` / `03-voluntary-disclosures.json` in
`.tmp/workday_recon/mavenir-m12-2-20261123-085753/`. Added blank fixtures and facts
to `tests/fixtures/workday/` (five HTML files total: chooser + four wizard pages).
Targeted local checks passed. Questions introduced a locale-prefixed URL ending
`/apply/applyManually`, shared by Disclosures; full month/day/year dates observed.
User reached Review without submitting and reported Back / Submit labels. No
Review snapshot or fixture: personal summary not exported, computer-use window
attachment failed twice after inventory refresh. Review DOM/automation ids and
sign-in/gate/interaction behavior remain unverified. Facts README is the review
artifact; M12.2 stays unchecked awaiting user review/decision on evidence gaps.
M12.3 and later milestones not started. Terminal `59640` and browser left open;
do not send a generic Review snapshot command. No automated click/fill/upload/
submission, no `app/` changes, no full regression rerun.

**Latest M12.2 update, 2026-11-23:** user confirmed My Experience ready; captured
`01-my-experience.json` in the fresh session's output folder. Added
`tests/fixtures/workday/my-experience.html` and updated its README with verified
date, upload, education, language and repeatable-section markup. Local blank/offline
fixture check and corrected scan passed (6 date segments, 1 empty file input).
Session `59640` remains open. User asked to navigate manually to Application
Questions and report readiness; no later page captured yet. M12.2 remains open.

**Current update 2026-11-23: M12.2 is authorized and IN PROGRESS.** Created
`tests/fixtures/workday/{README.md,application-chooser.html,my-information.html}`
from M12.1's saved structural evidence. Facts and fixture simplifications/gaps are
explicit; both fixtures passed local structural/offline/blank-control checks.
Corrected recon privacy check passed (8 synthetic markers absent). User chose
supervised capture of remaining pages. Fresh corrected recon process opened
Mavenir after sandbox navigation returned `ERR_NETWORK_ACCESS_DENIED`; user was
asked to navigate manually to My Experience. Current terminal session: `59640`;
output `.tmp/workday_recon/mavenir-m12-2-20261123-085753/`; no new capture yet.
Never request a snapshot from the older 2026-11-22 process. M12.2 stays unchecked;
M12.3 and Milestones 13-17 have not started. No application code changed.

## Current project status

**UPDATE 2026-11-12, later (latest; supersedes every status paragraph below where they differ): the user FORMALLY ACCEPTED Milestone 11 — Reliability and V1 Acceptance on 2026-11-12. Milestones 1–11 are ACCEPTED and JobCopilot V1 is ACCEPTED.** Accepted state: full regression **478 passed, 1 known warning** (Starlette TestClient deprecation); `compileall -q app` exit 0; supervised end-to-end validation **18/18 steps** with synthetic data and **no actual Submit click**; the known limitations and unresolved observations of the Milestone 11 section stand unchanged. **No real employer application has been submitted.** No application code, tests, schema, dependencies or runtime behavior changed for this acceptance record. No further milestone exists in the V1 plan; any further work needs separate explicit user authorization. See "Status update 2026-11-12 (latest) - Milestone 11 and V1 ACCEPTED" at the end of this file.

**UPDATE 2026-11-12: Milestones 1-10 are ACCEPTED. Milestone 11 — Reliability and V1 Acceptance was AUTHORIZED by the user on 2026-11-11 and IMPLEMENTED on 2026-11-12; it awaits the user's acceptance of V1 (see the Milestone 11 section at the end of this file). No real employer application has been submitted.** *(Superseded by the acceptance update above.)*

**UPDATE 2026-11-11: Milestones 1-10 are ACCEPTED. Milestone 10 — Application Tracking was implemented and then ACCEPTED by the user on 2026-11-11 (460 passed, 1 known warning; UI 16/16; see the Milestone 10 section below).**

Milestones 1–7 are complete and accepted (Milestone 5 with documented limitations; Milestone 6 accepted 2026-11-09). **Milestone 7 (Human review and mapping approval; review only, no filling): ACCEPTED by the user on 2026-11-10** (implemented 2026-11-09; see the Milestone 7 sections below). Browser UI verification: 61/61 checks passed. Latest full regression: `289 passed, 1 warning`. Jinja2 plain forms are retained; HTMX is not used and will not be introduced in V1 without separate approval. All approval integrity and security limitations below remain in force.

**Milestone 8 — Application Form Filling: AUTHORIZED and IMPLEMENTED 2026-11-10 (awaiting user acceptance; no live Greenhouse run yet; full regression 364 passed, 1 warning). Milestone 9 is NOT authorized.**

On 2026-11-09, Playwright reached the external Greenhouse page for the first time (earlier runs were denied network access). Milestone 3 public URL extraction (`POST /jobs`) has still not been run against a live page. Development moved from Codex to Claude Code on 2026-11-09. **Do not begin Milestone 9 or any later milestone without separate explicit user authorization.**

**UPDATE 2026-11-10 (current; supersedes the paragraph above where they differ): Milestone 8 was ACCEPTED by the user. Milestone 9 — Controlled Application Submission was AUTHORIZED and IMPLEMENTED on 2026-11-10 and awaits user review and acceptance. Full regression: 430 passed, 1 warning. No real application was submitted. Milestone 10 is NOT authorized. See the Milestone 9 section at the end of this file.**

## Preserved decisions and rationale

- V1 prepares one Greenhouse application at a time for human review; final submission is always manual.
- Candidate facts are local, user-maintained, and verified. Unknown or ambiguous values remain visible; no facts are invented.
- UI decision (current, 2026-11-10): FastAPI with Jinja2 plain HTML forms. HTMX is not used and must not be introduced in V1 without separate approval. React and other frontend frameworks are out of scope. *(HISTORICAL: it was originally approved as "Jinja2 and HTMX".)*
- Candidate data is a Pydantic-validated local YAML profile implemented in Milestone 4.
- Playwright uses temporary, non-persistent Chromium contexts. Cookies, passwords, OTPs, authentication sessions, and browser profiles are never persisted.
- CAPTCHA, OTP, login, password, unsupported-control, or uncertain browser state requires a handoff; access controls are never bypassed.
- FastAPI, Playwright/Chromium, Pydantic, and SQLite are the approved V1 baseline. LLM integration remains deferred.
- Local retention remains approved: profiles/resumes until explicitly deleted; application history until manually deleted; logs/evidence/screenshots for 30 days; successful temporary files removed after processing and failed-run temporary files after 7 days.

## Milestone 2 implementation

- `app/browser/browser_session.py` provides `BrowserSession`, which starts Playwright and Chromium, opens one page, returns `PageDetails(title, url)`, and releases context, browser, and Playwright resources on exit.
- Launch, navigation, and shutdown failures use explicit `BrowserLaunchError`, `BrowserNavigationError`, and `BrowserShutdownError` exceptions.
- The lifecycle uses no persistent browser profile and stores no browser state or sensitive page data.
- `architecture/browser-and-form-discovery.md` documents the browser lifecycle SOP. Form discovery and browser interaction remain unimplemented.

## Milestone 3 implementation

- `app/job_intelligence/models.py` defines the typed URL request, job record, and explicit per-field extraction issues.
- `app/job_intelligence/parser.py` deterministically extracts the authorized job facts from semantic HTML. It does not use an LLM or infer facts. Missing and ambiguous fields remain visible in `extraction_issues`.
- `app/job_intelligence/page_reader.py` uses the existing temporary `BrowserSession` to read rendered HTML transiently; `app/browser/browser_session.py` closes the page after reading and does not persist its content or browser state.
- `app/job_intelligence/repository.py` saves and retrieves normalized records in local SQLite. Raw HTML is never stored.
- `POST /jobs` accepts one validated HTTP(S) URL, reads/parses/persists it, and returns the typed record. `GET /jobs/{job_id}` retrieves it locally.
- `architecture/job-intelligence.md` is the Milestone 3 SOP; `architecture/data-contracts.md` and `architecture/system-overview.md` reflect the implemented contract and boundary.

## Files created or modified

- `app/browser/__init__.py` and `app/browser/browser_session.py` - browser lifecycle support.
- `tests/test_browser_session.py` - deterministic browser smoke and invalid-navigation tests.
- `architecture/browser-and-form-discovery.md` - Milestone 2 SOP.
- `requirements.txt` - bounded Playwright dependency.
- `README.md` - Chromium-install and browser-test instructions.
- `app/job_intelligence/` - local job-intelligence modules.
- `tests/test_job_intelligence.py` - parser, persistence, API, and malformed/ambiguous coverage.
- `architecture/job-intelligence.md` - job-intelligence SOP.
- `app/main.py`, `app/browser/browser_session.py`, `architecture/data-contracts.md`, `architecture/system-overview.md`, and `tests/test_browser_session.py` - Milestone 3 integration updates.
- `task_plan.md`, `findings.md`, and `progress.md` - Milestone 2 status and verification evidence.
- `app/candidate_profile/__init__.py`, `models.py`, and `service.py` - Milestone 4 profile contract and local YAML service.
- `candidate_data/profile.example.yaml` - placeholder-only profile template.
- `tests/test_candidate_profile.py` - profile load, validation, update, save, provenance, and ignored-path coverage.
- `requirements.txt` - bounded Pydantic and PyYAML dependencies (Milestone 4).
- `CLAUDE.md` - Claude Code guidance that defers to `BLAST.md` (2026-11-09).
- `BLAST.md`, `task_plan.md`, `findings.md`, `architecture/data-contracts.md`, and `architecture/browser-and-form-discovery.md` - 2026-11-09 documentation consistency fixes.
- `app/form_discovery/` (6 modules), `app/browser/browser_session.py` (`inspect_page`), `app/main.py` (`POST /form-discoveries`), `tests/test_form_discovery.py`, `tests/test_form_discovery_service.py`, `tests/fixtures/form_discovery/application_form.html` - Milestone 5.
- `architecture/browser-and-form-discovery.md`, `architecture/data-contracts.md`, `architecture/system-overview.md`, `BLAST.md`, `task_plan.md`, `findings.md`, `progress.md`, `README.md`, and `CLAUDE.md` - Milestone 5 documentation.

## Tests and verification

- `.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt` installed Playwright 1.64.1.
- `.\\.venv\\Scripts\\python.exe -m playwright install chromium` completed successfully.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` passed: `3 passed, 1 warning in 7.09s`.
- The deterministic `data:`-page test confirms Chromium launch, navigation, title capture, URL capture, and normal shutdown without a logged-in profile.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` passed after Milestone 3: `10 passed, 1 warning in 5.18s`. It covers valid, missing, ambiguous, and malformed job markup, SQLite save/retrieve, API validation/load/retrieve, and transient local rendered-HTML reading.

## Unresolved issue and blocker

- The application Python environment cannot resolve `example.com`: `socket.getaddrinfo` raises `[Errno 11001] getaddrinfo failed`. `nslookup` times out against configured DNS resolver `192.168.1.1` and direct public resolver `1.1.1.1`.
- ICMP reaches `1.1.1.1`, but TCP to `1.1.1.1:53` and `:443` fails. This indicates a router, network, or outbound-security restriction rather than a Chromium-specific failure.
- Python has no proxy variables or proxy configuration; WinHTTP and Windows user proxy settings are direct/disabled; no Chromium policy was present; and `BrowserSession` configures no proxy. No network, proxy, DNS, or browser settings were modified.
- The isolated Codex Playwright public-page recheck still raises `BrowserNavigationError` because that runtime denies external network access. This does not invalidate the successful system-browser public-page verification.
- The user-supplied Greenhouse URL was tested only for external navigation. Its underlying Playwright error was `net::ERR_NETWORK_ACCESS_DENIED`, confirming that this Codex execution environment denies Chromium external network access. No Greenhouse form discovery, extraction, filling, or submission occurred.
- The same Greenhouse URL was successfully loaded in system-default Google Chrome on 2026-11-08. The page title, role content, location, and public application form were visible. No login, form entry, upload, or submission occurred. Chrome showed a reCAPTCHA connectivity notice, but navigation passed.
- The Codex Playwright environment remains unable to reach external HTTP(S) pages. Milestone 3 public URL extraction is therefore implemented but not verified; only deterministic fixture parsing and a local `data:` browser page were verified. Do not claim external URL extraction works until a successful public-page job extraction is observed.

## Milestone 4 implementation

- `app/candidate_profile/models.py` provides version-1 Pydantic contracts for the approved YAML profile sections: personal information, location, professional summary, employment history, education, skills, certifications, online profiles, resume references, reusable answers, and application preferences.
- The structure and `profile_version` are mandatory. Candidate fields represented as `null` in the approved contract remain optional and are never invented. Structured entries validate required identity fields, URLs, dates, and chronological ranges.
- `app/candidate_profile/service.py` provides `ProfileService.load`, `save`, and `update`. It reports missing files, malformed YAML, non-mapping YAML, and validation errors explicitly; updates deep-merge explicit edits, validate before writing, and save atomically so existing valid information is not silently lost.
- Reusable answers carry provenance and verification status. `ai_generated` answers can only be `unverified`; explicit approval must be represented as `user_verified` before later mapping/filling work can use one.
- `candidate_data/profile.example.yaml` is a placeholder-only template. Actual `candidate_data/profile.yaml` and `candidate_data/resumes/` are ignored by version control. No profile endpoint, LLM feature, job matching, form mapping/filling, resume rewriting, or submission work was added.

## Milestone 4 tests and verification

- `.\\.venv\\Scripts\\python.exe -m pytest -q tests\\test_candidate_profile.py` passed, then passed again after final documentation/code cleanup: `8 passed in 0.26s`.
- `.\\.venv\\Scripts\\python.exe -m compileall -q app` completed.
- The prior report of a complete-suite `TestClient`/Windows `socket.socketpair()` hang was investigated on 2026-11-09 and is superseded by the successful full regression result below.
- This checkout has no `.git` directory, so `git check-ignore` cannot verify ignore rules here; the profile test directly verifies the required private paths remain in `.gitignore`.

## 2026-11-09 - TestClient/socket-pair investigation

- A direct `socket.socketpair()` probe completes normally. The earlier apparent probe hang was caused by a default non-daemon `threading.Timer` used for diagnostics: it kept the interpreter alive after the socket-pair call had already completed. A daemonized timer that was cancelled after the call confirmed normal exit.
- A standalone `TestClient(app).get("/health")` returns HTTP 200 and `{"status": "ok"}`. The existing TestClient API tests also pass as part of the suite.
- Installed versions: CPython 3.11.5 (64-bit), FastAPI 0.162.0, Starlette 1.10.0, HTTPX 0.28.1, pytest 8.4.2, and AnyIO 4.16.0. `pip check` reports no broken requirements. The installed dependency metadata is compatible: FastAPI requires `starlette>=0.46.0`, and Starlette's full extra supports HTTPX `>=0.27.0,<0.29.0`.
- `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` completed: `18 passed, 1 warning in 4.42s`. This is the reliable complete-suite command. The only warning is Starlette's non-blocking deprecation notice for its legacy HTTPX TestClient integration.
- No dependency upgrade, additional framework, or candidate-profile implementation change was made. There is no current dependency-compatibility or Windows socket/runtime blocker. Do not begin Milestone 5 without explicit authorization.

## 2026-11-09 - Documentation consistency fixes

- The `BLAST.md` checkboxes in §4.1 and §9 are synchronized with `task_plan.md`, which is now named as the live status tracker. The Playwright public-page step stays unticked with an explanation.
- `BLAST.md` §3.2 records the implemented feature-package layout as a deviation from the proposed layer folders.
- `architecture/data-contracts.md` shows which contracts are implemented and documents the full implemented `JobRecord`, including why `"pending"` is not used.
- `architecture/browser-and-form-discovery.md` documents `read_page_html` alongside `open_page`.
- `findings.md` labels stale Task 0 / Milestone 1 gate text as historical and records the review outcome.
- Documentation only; no application code or tests changed.

## Resolved decisions before Milestone 5 (historical)

- Test pages: primary is the VML/WPP Greenhouse page. A secondary page is approved in principle, but its URL is still missing.
- Storage: transient only, with `discovery_<id>` and `field_<discovery_id>_<seq>` identifiers.

## Milestone 5 - Greenhouse form discovery (ACCEPTED 2026-11-09)

**Status:** ACCEPTED by the user on 2026-11-09 with documented limitations. Milestone 6 is **not** authorized.

**Approved final decisions (2026-11-09):**
- Invisible reCAPTCHA is a warning (`captcha_present_invisible`), not a blocker. A visible CAPTCHA challenge blocks discovery. CAPTCHA is never solved, bypassed, or clicked. No CAPTCHA warning is not proof that no CAPTCHA exists.
- A bounded pre-scan wait of at most 2 seconds (`PRE_SCAN_WAIT_MS` in `dom_scan.py`) runs after the `load` event and before the DOM scan. It is Playwright's passive timer, with no click, focus, typing, scroll, or submit. Callers may shorten it, never lengthen it.
- Custom comboboxes (options need interaction) and date-year inputs stay `unsupported`, with no interaction-based discovery. They need manual handling.

**What exists:**
- `app/form_discovery/`:
  - `models.py`: `RawPageScan` (browser evidence) and `DiscoveryReport` / `DiscoveredField` (public contract).
  - `dom_scan.py`: one read-only `page.evaluate`; never reads `.value`, `.checked`, or `.files`; no events, focus, clicks, or submission.
  - `builder.py`: pure-Python gates, label precedence, evidence-based required state, radio/checkbox grouping, duplicate detection, statuses, summary.
  - `service.py`: one-at-a-time lock (`DiscoveryInProgressError`); browser, navigation, and inspection errors become `failed` reports.
  - `__main__.py`: supervised CLI.
- `BrowserSession.inspect_page(url, inspector)` always closes the page.
- `POST /form-discoveries` (Greenhouse hosts only; 409 if busy). There is no GET endpoint because nothing is stored.

**Supported controls:**
- text, email, tel, url, textarea, native select (with options), checkbox, checkbox_group, radio_group, and file (never uploaded).
- Hidden inputs (values never read), buttons (never clicked), CAPTCHA response fields, and aria-hidden helper inputs are reported as `informational`.
- Unsupported: other input types, comboboxes without DOM options, and custom ARIA or contenteditable widgets.

**Gates (status `blocked`, no fields):** visible CAPTCHA, password input, OTP input, login-like path, and unexpected host redirect. Invisible reCAPTCHA is a warning (approved).

**Tests:** 63 discovery tests (`tests/test_form_discovery.py` with 58, `tests/test_form_discovery_service.py` with 5). Full suite: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` gave **81 passed, 1 warning in 20.91s** (the known Starlette deprecation). Static fixture tests skip the wait (`wait_ms=0`); dedicated tests cover the 2-second cap, a late invisible badge, a late visible challenge, and no interaction during the wait.

**Live Playwright results (latest result is listed first; older results are kept as history):**
- *LATEST, both pages with the 2-second wait (agent run, headed, read-only, 2026-11-09):*
  - Primary (VML/WPP): 41 controls: 11 supported, 0 ambiguous, 8 unsupported, 21 informational, 1 restricted; warnings `captcha_present_invisible` and `iframes_not_inspected`.
  - Secondary (Guidepoint): 48 controls: 13 supported, 0 ambiguous, 11 unsupported (8 comboboxes, 2 date-year inputs, 1 hidden phone-country listbox), 24 informational; the same two warnings.
  - The wait adds exactly 4 controls on each page: the phone widget's hidden "List of countries" listbox (unsupported, `custom_control`), one extra combobox, one extra button, and the reCAPTCHA response textarea (informational). This explains the earlier 41-versus-37 difference.
- *User-accepted figures (supervised, headed, before the wait):*
  - Primary (VML/WPP): 37 controls, 11 supported, 1 restricted (Website Password), 6 unsupported, 19 informational, 0 ambiguous, `partial`.
  - Secondary (Guidepoint `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`): 44 controls, 13 supported, 9 unsupported (7 comboboxes and 2 date-year inputs), 22 informational, 0 ambiguous, no page issues.
- *Historical (unsupervised, headless, earlier 2026-11-09):* primary 41 controls: 12 / 0 / 8 / 21 (before the credential rule), with the same two warnings.
- *Safety:* "Website Password (if applicable)" is `sensitive`, status `restricted`, issue `credential_field`; never to be mapped or filled.

**Persistence and security checks:**
- No files are written (tested with `chdir` to an empty temp directory).
- The service retains no state (tested).
- `data/jobcopilot.sqlite3` is unchanged.
- Hidden and prefilled values are absent from reports (tested).
- No fill, click, focus, keydown, or submit events fire, and the URL is unchanged (tested).
- The package contains no candidate-profile, SQLite, file-write, screenshot, logging, or fill/click calls (static test).

**Known limitations (accepted):**
- Custom combobox options are not discovered (needs interaction).
- Date-year inputs are unsupported.
- Only the main frame is inspected.
- Multi-page application wizards are unsupported.
- Invisible CAPTCHA detection is timing-dependent despite the bounded wait.
- Credential fields ("Website Password (if applicable)") are restricted and cannot be mapped or filled.
- A lone checkbox can be labelled only "Yes"; the question text is outside its label evidence.

## Milestone 6 - Field mapping (IMPLEMENTED 2026-11-09; ACCEPTED 2026-11-09)

**Status:** ACCEPTED (2026-11-09). Proposals only. *(Historical note: at implementation time Milestone 7 was not yet authorized; it has since been implemented and accepted on 2026-11-10.)*

**What exists** (SOP: `architecture/field-mapping.md`):
- `app/field_mapping/`: `models.py` (`MappingReport`, `FieldMappingResult`, with validators that forbid blank proposals and matched-but-restricted results), `normalizer.py`, `aliases.py` (controlled registry, validated at import), `safety_rules.py` (restricted registry), `mapper.py` (`map_fields`, pure), `service.py` (`FieldMappingService`, loads the profile via `ProfileService`, withholds error details).
- `POST /field-mappings` in `app/main.py` (body is a `DiscoveryReport`; 404 no profile, 409 unusable profile, 422 bad body). No GET: nothing is stored.

**Algorithm:** every discovered field gets one result. Order: informational, restricted, unsupported, missing label, discovery-ambiguous, duplicate label, schema gap, alias registry (canonical = high, alias = medium), verified reusable answer (high), else unmapped. Exact normalized equality only; no fuzzy, semantic, or LLM matching.

**Real profile paths used:** `personal_information.full_name|email|phone`, `location.city|region|country`, `application_preferences.salary_expectations|notice_period`, `online_profiles[i].url` (entry selected by exact label LinkedIn, GitHub, Portfolio, Website), `resume_references[0]` (artifact reference only), `reusable_answers[i].answer` (verified only).

**Restricted (never mapped):** credentials/authentication, work authorization, sponsorship, citizenship/immigration, race/ethnicity, gender, disability, veteran, other protected/EEO. `application_preferences.work_authorization` and `requires_sponsorship` are never mapping sources even though the profile stores them.

**Decisions to know:** the profile has no first/last name, so those fields are manual (name is never split); `informational` status was added so no discovered field is dropped; comboboxes and date-year inputs stay manual; choice controls need an exact option match; `willing_to_relocate` is not mapped; no UI was built (review UI is Milestone 7).

**Tests:** 134 cases in `tests/test_field_mapping.py` (no browser). Full suite: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` gave **215 passed, 1 warning in 23.60s**. Static test: the package has no browser, sqlite, logging, network, file-write, or fill/click calls.

**Known limitations:** no live end-to-end run was done (synthetic fixtures only); the restricted registry is label-based, so human review is the backstop; see the SOP.

## Milestone 7 - Human review and mapping approval (IMPLEMENTED 2026-11-09; ACCEPTED 2026-11-10)

**Status:** authorized and implemented (review and approval only). No form filling, browser interaction, or persistence. The next milestone is **not** authorized. SOP: `architecture/review-and-approval.md`.

**What exists** (`app/mapping_review/`):
- `service.py` `MappingReviewService`: in-memory reviews, at most one live (a new start supersedes the old). The server runs the Milestone 6 mapper itself; a client sends only a discovery report and decisions.
- Decisions on **matched** fields only: approve, reject, correct (validated per control, labelled `user_provided_for_this_application`, never written to the profile), manual, reopen. Restricted, unsupported, informational, manual-required, and unmapped fields accept no decision, are always visible, and carry their reason. Eligibility is re-checked on every request.
- Integrity: a snapshot digest (discovery id, whole-profile fingerprint, mapping-rules version, per-field digests); every request re-maps against the current profile and rules and invalidates the review on any difference; `complete` issues an `ApprovalArtifact` signed with HMAC-SHA256 under a per-process random key; `verify` checks signature, review, expiry, and freshness. A restart invalidates all approvals.
- Transient: 60-minute absolute TTL; expired and invalidated sessions are wiped and left as tombstones for 1 hour (max 20). No SQLite, files, logs, or profile writes.
- Routes: `GET /reviews/new`, `POST /reviews`, `GET /reviews/{id}`, `POST /reviews/{id}/fields/{field_id}/decision`, `POST /reviews/{id}/complete`, `POST /reviews/{id}/verify`. They serve JSON, or HTML for browsers. Templates are in `app/templates/mapping_review/`, CSS in `app/static/review.css`.
- `jinja2` was installed and added to `requirements.txt` (approved stack, previously missing). HTMX is not vendored; the pages are plain forms.

**Tests:** 74 cases in `tests/test_mapping_review.py` (no browser). Full suite: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` gave **289 passed, 1 warning in 41.40s**. Mutation checks confirmed that skipping revalidation or the signature check makes tests fail.

**Known limitations:** only matched fields can be corrected (a missing value stays manual); the whole-profile fingerprint invalidates on any profile change; the discovery report is client-supplied and unsigned, so an approval proves what the user reviewed, not that it came from the live page; HTMX is not used; the screen was checked in a real Chromium browser on 2026-11-10 (see UI acceptance verification below); no live end-to-end run was performed. The BLAST.md section 9 numbering differs from the user's (BLAST's Milestone 7 included filling); a dated note records the split and later milestones were not renumbered.

## Outstanding decisions

1. How Milestone 7 handles combobox, date-year, and other unsupported fields: manual handling is the approved position. Interaction-based discovery would need separate authorization.
2. Whether to add `first_name` / `last_name` to the profile schema (an approved schema change would be needed).
3. Whether Milestone 7 should map `willing_to_relocate` or other booleans to yes/no controls.
4. Milestone 7 acceptance: DONE (2026-11-10). Authorization of the filling milestone: still pending.
5. Whether a user may type a value for a field with no proposed value; whether to vendor HTMX (HISTORICAL: resolved 2026-11-10, HTMX not used); numbering of milestones after 7; whether discovery reports should be signed or fetched server-side.

## Milestone 7 - UI acceptance verification (2026-11-10)

No application code or approval logic was changed; no defect was found. Milestone 8 was not started.

- Method: the real `app.main` app served by uvicorn, with the review service pointed at a synthetic profile (Alex Example) and a synthetic 12-field discovery report. A throwaway launcher and Playwright driver (kept outside the repo, in the session scratchpad) drove headless Chromium through the real pages. The launcher used a file-based clock offset (to simulate expiry) and a drift flag (to simulate a changed mapping). No real candidate data was used.
- Result: 61 checks, 61 passed (first run 58/61; all 3 were driver mistakes, fixed in the driver, none in the app).
- Review operations seen working in the browser: proposed mappings with value, source, confidence and explanation; approve; reject; reopen; correct (text, tel, and select controls; invalid phone gives a clear error that does not echo the value); manual handling; restricted fields (no value shown, no actions, all five decision attempts refused with 409); unsupported combobox (no actions, refused with 409); completion summary and in-page integrity verification. Corrections left the profile file byte-identical.
- Integrity: valid artifact verifies; a modified approved value, a bad token, a malformed token, and a removed field are rejected (403 token_invalid); a modified profile gives invalidated/profile_changed (409); a changed mapping gives invalidated/mapping_changed (409) and the drifted value is not leaked; a review past its 60-minute TTL is rejected (410) and wiped; after a server restart the old artifact is rejected (403 token_invalid, since the per-process key changed) and the review page returns a readable 404; starting a second review supersedes the first.
- UX: no overlap, clipping or horizontal overflow at 1280px or 390px (automated geometry checks plus screenshots viewed); status badges and group headings clear; "Complete review" is disabled while fields are pending, and a forced submit and the API both refuse with "5 eligible field(s) still need a decision."; synthetic work-authorization and password strings never appear in any page or in the artifact; no uncaught JavaScript errors.
- Architecture: the UI uses Jinja2 plain forms (POST then redirect). HTMX is not used and was not introduced; adopting it needs explicit approval.
- Regression: `289 passed, 1 warning` (the known Starlette TestClient warning); `compileall` exit 0; `data/jobcopilot.sqlite3` timestamp unchanged (2026-11-08 06:13).
- Limits of this check: headless Chromium on Windows only; dark mode and other browsers were not viewed; the expiry and drift cases used a test clock and flag, not a 60-minute wait or a real rules edit; the tamper tests were sent through the JSON API from the browser, not by editing the page.

## Next recommended task

Milestone 7 is accepted. Milestone 8 is implemented (see its section above). Await user acceptance and a supervised live test; the next milestone is NOT authorized.

## Milestone 8 - Application Form Filling (IMPLEMENTED 2026-11-10; awaiting user acceptance)

**Status:** authorized by the user and implemented on 2026-11-10. It fills **approved fields only** from a verified Milestone 7 approval artifact and **never submits**. Full regression: `364 passed, 1 warning` (289 existing + 75 new). **No live Greenhouse run has been performed**; fixture tests are not a live result. Milestone 9 and later are NOT authorized. SOP: `architecture/application-execution.md`.

**What exists** (`app/application_execution/`): `approval_gate.py` (reuses `MappingReviewService.verify` and the new read accessor `approved_discovery`), `page_verifier.py` (identity plus canonical structural fingerprint comparison of a fresh live discovery against the reviewed snapshot), `locator_resolver.py` (one visible, enabled control from its id or name), `resume_resolver.py`, `fill_planner.py`, `fill_executor.py` (the only module that changes a control), `readback_verifier.py`, `browser_worker.py` (one thread owns the browser), `service.py` (explicit state machine), `routes.py` and templates in `app/templates/application_execution/`.

**Flow:** `POST /executions` (artifact or completed review id) -> verify approval -> reopen the exact reviewed URL -> gates (CAPTCHA, password, OTP, login, redirect) -> identity (host, path, title) -> fresh discovery -> structural comparison (abort on any material difference) -> value-free preview -> `POST /executions/{id}/confirm` with `confirm_fill` (and a separate `confirm_upload` for the resume) -> re-check page, fill, read back each field, final verification pass -> window left open for the user. Cancel/release via `POST /executions/{id}/cancel`.

**Safeguards:** nothing changes before explicit confirmation; pre-existing values are never overwritten or exposed; restricted and unsupported fields are never touched (a restricted field in an approval aborts everything); first failure stops filling and is not retried; browser released on block, cancel, failure, shutdown; results transient, with no candidate values or paths in any view; a static test forbids click, key presses, script evaluation, submit, SQLite, logging and file writes in the package.

**Supported:** text, email, tel, url, textarea, native select, radio group, checkbox and checkbox group (dormant: the mapper proposes none), the one approved resume. **Manual:** comboboxes, date-year, custom ARIA, contenteditable, iframes, wizards.

**Known limitations:** no live run; strict structural comparison (a late-rendering widget can abort with `fields_added`/`fields_removed`); no correction flow for pre-existing values; real-app headed launch and the execution pages were not exercised in a visible browser; Chromium redirects bypass Playwright routing, so tests simulate location changes with `history.replaceState`.

**Next recommended task:** user acceptance, a supervised live test on one public Greenhouse page with synthetic data, then separate authorization for the next milestone.
**Live test (2026-11-10, Guidepoint, supervised, headed, synthetic data):** completed; Email, Phone and LinkedIn Profile filled and read back; nothing submitted; resume upload, pre-existing values and blocked gates not exercised live. Details in `progress.md`.

## Milestone 9 - Controlled Application Submission (IMPLEMENTED 2026-11-10; awaiting user acceptance)

**Authorization and amendment.** On 2026-11-10 the user accepted Milestone 8 and authorized Milestone 9. This supersedes the earlier rule that the user must click the final submit button: JobCopilot may make one native submit click for one Greenhouse application after the user explicitly authorizes that exact application on the local final-review screen. Not authorized: bulk/unattended/scheduled applications, account creation, credentials/OTP, CAPTCHA bypass, answers to restricted questions, other ATS, LLMs, HTMX, Milestone 10. Numbering: accepted milestones keep their numbers; the original plan's "application tracking" and "reliability and V1 acceptance" items are still unbuilt (see `task_plan.md`).

**1. Files created and modified**
- Created: `app/application_submission/` (`__init__.py`, `models.py`, `repository.py`, `inspection.py`, `submit_locator.py`, `submit_executor.py`, `outcome_verifier.py`, `service.py`, `routes.py`); `app/templates/application_submission/` (`new.html`, `submission.html`, `error.html`); `tests/test_application_submission.py`; `architecture/application-submission.md`; `.tmp/ui_verify_milestone9.py` (throwaway UI driver, not in version control).
- Modified: `app/application_execution/service.py` (in-memory `ExecutionHandoff` kept after a completed fill; `handoff()`, `browser_open()`, `release_handoff()`, `set_submission_busy_probe()`; refuses release/supersede while a submission is preparing or in flight; wording), `app/application_execution/models.py` (the `submission` sentence), `app/templates/application_execution/{base,new,execution}.html` (wording; a "Prepare the final submission review" button on a completed execution), `app/main.py` (repository, service, router, `atexit`), `BLAST.md` (§13 amendment, invariant 3 note), `architecture/{application-lifecycle,data-contracts,system-overview}.md`, `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`.

**2. Implementation flow.** `POST /submissions {execution_id}` (inspect only) -> execution `completed` with its browser open and the application not already locked -> approval re-verified -> fresh live discovery on the browser thread -> gates, Greenhouse host, identity, structure vs. the reviewed snapshot, fingerprint equal to the filled page -> read-back of every automatically filled value -> unresolved required fields listed -> company/title identified -> exactly one native submit control, form action host allowed -> final review with a binding digest (`awaiting_final_confirmation`) -> `POST /submissions/{id}/confirm` with three explicit flags, the digest and an attestation per unresolved required field -> on the browser thread: full re-inspection, digest must match, presence check of attested fields, atomic SQLite claim, ONE `Locator.click()`, read-only evidence polling -> `submitted` (positive portal evidence) or `submission_unknown` (never retried; the user reconciles).

**3. State machine and persistence.** `preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting -> submitted | submission_unknown`; `blocked | failed_before_submission | cancelled` when nothing was clicked; `submission_unknown -> submitted | not_submitted` only by user reconciliation. Table `application_submissions` in `data/jobcopilot.sqlite3` holds identifiers, company, title, URL without query, timestamps, state, evidence type/reference, reason codes and two counts; a partial UNIQUE index allows one `submitting|submitted|submission_unknown` row per application; the claim is atomic and committed before the click; a restart turns `submitting` into `submission_unknown`. Routes: `GET /submissions/new`, `POST /submissions`, `GET /submissions/{id}`, `POST /submissions/{id}/confirm`, `/cancel`, `/reconcile`.

**4. Tests and regression.** `tests/test_application_submission.py`: 66 cases (real Chromium, synthetic pages, local receiver counting POSTs). `.\.venv\Scripts\python.exe -m pytest -vv --durations=10`: **430 passed, 1 warning** (the one warning is the known Starlette TestClient deprecation). `compileall -q app`: exit 0.

**5. Browser UI verification.** Headed UI verification (`.\.venv\Scripts\python.exe .tmp\ui_verify_milestone9.py`; real app under uvicorn, the app's own headed Chromium routed to the local receiver, a second headed Chromium driving the real HTML pages; synthetic data): 25/25 checks passed over two scenarios - (a) receiver confirms: preview, fill, separate prepare button, final review names company and role, the action reads "Submit application to Example Co", a click with no ticks is refused, reload does not submit, an unattested/empty required field is refused, then `submitted` with exactly one POST, evidence shown, a repeated confirm callback returns 409, the database row is `submitted`; (b) receiver gives no confirmation: `submission_unknown`, still exactly one POST, reconcile refused without the tick, then recorded as not submitted. The review-screen screenshot was inspected.

**6. Mutation tests.** Mutation checks (throwaway edits by a harness that always restores the file; each run of `tests/test_application_submission.py -x`): 12 of 12 killed - removing the final-confirmation guard, the state guard (duplicate callback/double click), the partial UNIQUE index, the lock lookup, positive-result verification, the pre-click inspection, the click-time digest comparison, the single-control rule, the evidence requirement in the repository, the claim before the click, the manual attestation requirement, and the value read-back. The digest-comparison mutant survived the first run (65 tests); a test was added (`test_a_change_only_the_binding_digest_covers_invalidates_the_confirmation`) and it is now killed.

**7. Known limitations**
- **No real employer application was submitted, and no live Greenhouse page was contacted for Milestone 9.** All results are from synthetic pages at a fake Greenhouse URL through Playwright routing with a local receiver. A fixture result is not a live result. The real `data/jobcopilot.sqlite3` has the new table with 0 rows.
- The confirmation vocabulary is small (three text patterns, one URL pattern). A real portal confirmation that is not recognised gives `submission_unknown`, never a false `submitted`; Greenhouse's real confirmation page has not been observed.
- Manual values are attested, not inspected (non-restricted fields get a presence-only check). Required detection depends on discovery's `required` state.
- Only a `completed` execution is submittable; `partial` is not, and a form with no automatically filled field is `nothing_verified`. Any answerable-field change (including a conditional question revealed by the user's own answers) blocks and needs a new review.
- Script-driven submission (no native control inside a `<form>`) and iframes are unsupported.
- If the outcome cannot be written after a confirmed click, the row stays `submitting` and becomes `submission_unknown` at the next start (fail closed).
- The UI driver ran on Windows Chromium only; it lives in `.tmp/`.

**8. Deviations from the authorization.** Deviations: (1) a `blocked` submission keeps the browser window open (the authorization's section 9 says release on block) so the user can handle a gate or manual step and re-prepare; it is released by "Release browser", cancel, a new execution, or shutdown. (2) Extra states `preparing` (internal) and `not_submitted` (user-reconciled negative outcome). (3) Importing `app.main` now creates the `application_submissions` table in `data/jobcopilot.sqlite3` and runs restart recovery (database only; no browser).

**9. No real application was submitted during development.** No live Greenhouse page was contacted for this milestone; the receiver was local; the real database's `application_submissions` table has 0 rows.

**10. Next recommended task.** User review and formal acceptance of Milestone 9. Do not start Milestone 10. A first real submission must be the user's own decision on a specific application, supervised, with their final confirmation on that exact application.

## Milestone 9 - review corrections (2026-11-10; no new features; Milestone 10 not started)

**1. Database initialization.** Importing `app.main` no longer creates the `application_submissions` table or runs restart recovery. `SubmissionRepository` now has a side-effect-free constructor and an explicit, idempotent `initialize()` (schema, partial UNIQUE index, then recovery); a FastAPI lifespan in `app/main.py` calls it at startup (database only; no browser; nothing submitted). The persistence contract is unchanged. Tests call `initialize()` explicitly; a new test proves construction creates nothing, an interrupted `submitting` row stays untouched until startup, and the lifespan recovers it. Verified from an empty directory: after import only `jobs` exists; after startup `application_submissions` exists too. (The Milestone 3 `jobs` table is still created when `JobRepository` is constructed; not changed.)

**2. Regression.** Full regression after the corrections: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` - **431 passed, 1 warning in 1012.44s (0:16:52)** (430 before; +1 lifespan test). The one warning is the known `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`; no new warning. The run was slow because the machine was busy (the earlier 430-test run took 292-345 s). `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0, no output. Focused run of the submission module before the full run: 67 tests.

**Mutation re-run.** Mutation re-run (round 2, `tests/test_application_submission.py -x`, harness restored every file and verified it): 11 of 11 killed - never releasing the browser on cancel/failure (R1) and after a confirmed submission (R2); claim without the awaiting-state guard (A1); no unique index (A2); no state guard for a duplicate callback or double click (D1); no lock lookup for a duplicate application (D2); restart not recovering an interrupted attempt (D3); no positive-result verification (U0); a failed click (U1) or a lost browser after the click (U2) reported as submitted; and a lifespan that does not initialize the store (L1). Round 1 (12 mutants) remains as recorded above.

**3. Live Greenhouse verification (non-submitting).** Live non-submitting verification (2026-11-10, supervised, headed; page `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`; driver `.tmp/live_m9_nonsubmitting.py`; synthetic profile "Alex Example" in a temporary folder, empty resume folder so no resume exists or is uploaded; temporary SQLite file, not `data/`; `submit_executor.click_once` was replaced by a function that raises and `confirm` was never called, so no click was possible): discovery `partial`, 47 controls, only warning `iframes_not_inspected`, final page = the requested host and path, title "Job Application for Survey Data Automation Specialist at Guidepoint" (identity verified). Milestone 7 approval: 3 fields. Milestone 8: preview named Survey Data Automation Specialist at Guidepoint; filled and read back Email, Phone, LinkedIn Profile (3 of 3, 0 failed, 0 pre-existing); one restricted question ("Do you have the right to work in India?") was never touched. Milestone 9 `prepare`: state `awaiting_final_confirmation`; company and title identified; destination `job-boards.greenhouse.io/guidepoint/jobs/8893804002`, form action host `job-boards.greenhouse.io`; exactly one native control "Submit application" found; 3 filled fields re-verified by read-back; resume status "not uploaded by JobCopilot"; 14 unresolved required fields listed for attestation (First Name, Last Name, Resume/CV, free-text questions, one consent checkbox, and 7 comboboxes of which one is restricted); warnings `captcha_present_invisible` and `iframes_not_inspected` shown; the persisted row was `awaiting_final_confirmation` with no attempt time. Browser handoff: the window stayed open after the review was prepared and for a 10-second observation window; cancelling the review released it (`browser_open` false). No CAPTCHA challenge, login, OTP or network restriction occurred. **Nothing was submitted and no click was attempted.** Not exercised live: the click, the portal's confirmation page, `submission_unknown` handling (these exist only in fixtures); a real submit control was only located, never clicked.

**Files changed for the corrections:** `app/application_submission/repository.py`, `app/main.py`, `tests/test_application_submission.py`, `architecture/application-submission.md`, `progress.md`, `CHATGPT_HANDOFF.md`, `CLAUDE.md`, `task_plan.md`, `findings.md`.

**No real application was submitted.** The live check hard-disabled the click and never called confirm; the real database's `application_submissions` table has 0 rows.

**Known limitations:** unchanged from the Milestone 9 section above; in particular the actual click, Greenhouse's real confirmation page and `submission_unknown` handling have not been observed live.

**Next recommended task:** user review and formal acceptance of Milestone 9 as corrected. Do not start Milestone 10.

## Status update 2026-11-11 - Milestone 9 ACCEPTED

The user formally accepted Milestone 9 (as corrected on 2026-11-10). Milestones 1-9 are accepted. Milestone 10 and any later milestone are NOT authorized; each needs separate explicit user authorization. The original plan items "Application tracking" and "Reliability and V1 acceptance" are still unbuilt. No real application has been submitted. Full regression at acceptance: 431 passed, 1 warning.

## Status update 2026-11-11 (latest) - Milestone 10 ACCEPTED

The user formally accepted Milestone 10 - Application Tracking on 2026-11-11. **Milestones 1-10 are ACCEPTED.** Accepted state: full regression 460 passed, 1 known warning (Starlette TestClient deprecation); headless UI verification 16/16; limitations as listed in the Milestone 10 section below. **Milestone 11 - Reliability and V1 Acceptance is NOT AUTHORIZED and NOT STARTED**; it needs separate explicit user authorization. No code, tests, schema or runtime behavior changed for this acceptance record. No real application has been submitted.

## Milestone 10 - Application Tracking (AUTHORIZED and IMPLEMENTED 2026-11-11; ACCEPTED by the user 2026-11-11)

**Numbering (decided by the authorization, recorded in `BLAST.md` §14):** Milestones 1-9 accepted; **Milestone 10 = Application Tracking** (this section); **Milestone 11 = Reliability and V1 Acceptance, NOT authorized and not started.**

**1. Summary.** Every application run (one Milestone 8 execution opened from a verified approval, plus the Milestone 9 final reviews made from it) is now persisted in SQLite with an append-only event log, survives restarts, and is shown on a local history screen with a detail/timeline view. The user's own outcome report is stored and displayed separately from technical state. Failed, blocked, cancelled, incomplete, interrupted and unknown runs can be opened. Tracking observes only: it never starts, retries, restarts or submits, never touches a browser, and never writes the Milestone 9 table. SOP: `architecture/application-tracking.md`.

**2. Data model and state design.** Table `application_runs` (run id, application key and URL without query, company and job title from the reviewed page title or `null`, `job_id` only when exactly one job record matches host + path, review/discovery/execution ids, latest `submission_id`, `previous_run_id`, CHECK-constrained `workflow_state`, `last_reason`, timestamps, `user_report_status`/`note`/`reported_at`) and `application_run_events` (foreign key to the run, per-run sequence, kind `transition` or `user_report`, from/to state, reason, reference, note, time). Run states: `approved -> page_verification -> awaiting_fill_confirmation -> filling -> verification -> filled | partially_filled`, outcomes `blocked | failed | cancelled`; `filled -> submission_review -> awaiting_final_confirmation -> submission_confirmed -> submitted | submission_unknown`, with `submission_blocked | submission_failed | submission_cancelled`; `submission_unknown -> submitted | not_submitted` only through Milestone 9 reconciliation; in-flight states become `interrupted` at startup (reason `process_restart`). Illegal transitions are refused; run row update and event insert are one transaction. The technical submission state is read from `application_submissions` by id at view time and never copied (one source of truth). User report statuses: `not_reported | reported_submitted | reported_not_submitted`; never inferred from, and never changing, technical state.

**3. Files.** Created: `app/application_tracking/{__init__,models,repository,service,routes}.py`, `app/templates/application_tracking/{base,history,detail,error}.html`, `tests/test_application_tracking.py`, `architecture/application-tracking.md`. Modified (hooks and wiring only): `app/application_execution/service.py` (optional `tracker`, run id, transition notification), `app/application_execution/models.py` (`ExecutionView.run_id`), `app/application_submission/service.py` (optional `tracker`, notification with reasons), `app/application_submission/repository.py` (`list_all`, read only), `app/job_intelligence/repository.py` (`find_by_application_url`, read only), `app/main.py` (repository, service, router, lifespan initialization after the submission repository), the two existing base templates (history link), `app/static/review.css`, `tests/test_application_execution.py` (`make_env(tracker=...)` pass-through), `tests/test_application_submission.py` (lifespan test isolates the tracking repository), plus `BLAST.md`, `architecture/{data-contracts,application-lifecycle,system-overview}.md`, `task_plan.md`, `findings.md`, `progress.md`, `CLAUDE.md`, `README.md`.

**4. Routes and screens.** `GET /applications` (history table: company, job title, URL, started, last updated, workflow state with reason, technical submission state, your report; untracked Milestone 9 rows; tracking-error banner; empty state), `GET /applications/{run_id}` (technical state section, your-report section with a plain form, references with links to the job record and the previous run, timeline), `POST /applications/{run_id}/report` (form or JSON; 422/404/403). JSON is returned when HTML is not requested. The review and filling pages link to the history.

**5. Schema and migration.** `TrackingRepository.initialize()` is idempotent (`CREATE ... IF NOT EXISTS`, index) and runs only from the FastAPI lifespan after `SubmissionRepository.initialize()`; constructing or importing creates nothing. No backfill: Milestone 9 rows without a run are listed as stored, never reconstructed. Existing tables are untouched.

**6. Verification.** `tests/test_application_tracking.py`: 29 tests (persistence, foreign keys and invalid references, duplicate and rollback handling, idempotent initialization not at import, restart recovery, explicit state machine, hook journeys, user reports and their independence from technical state, `submission_unknown` staying unknown until Milestone 9 reconciliation, history/detail/empty/unavailable/sensitive-data checks, static package guarantees, three real-Chromium integration tests including a tracked synthetic one-shot submission and a broken tracking store that changes nothing). Full regression `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider`: first run **460 passed, 1 warning in 208.00s**; final run after every change **460 passed, 1 warning in 208.53s (0:03:28)**. The warning is the known Starlette TestClient deprecation. `compileall -q app`: exit 0. Headless UI check of the real app with a seeded temporary database at 1280px and 390px: **16/16 checks passed** (after two driver fixes and one CSS/template fix for table overflow; screenshots viewed).

**7. Warnings, limitations, untested.** Runs are recorded from the start of controlled filling (discovery, mapping and review stay transient by earlier decisions). A `filled`/`partially_filled` run keeps that last known state after a restart (the detail says no browser window is open); an unknown outcome from a previous process can be reconciled only while the Milestone 9 in-memory view exists, otherwise the history shows it as unknown and the user records their report. Tracking failures never stop a fill or a submission; they are shown in a banner. Company/title come from the Greenhouse title pattern. No live Greenhouse run was done for this milestone (none required). The real `data/jobcopilot.sqlite3` gained the empty tracking tables when the Milestone 9 lifespan test ran before it was isolated; all tables there have 0 rows.

**8. Milestone 9 safeguards unchanged.** The single click, explicit confirmations, binding digest, atomic claim, unique index, positive-evidence rule, never-retry and user-only reconciliation are untouched; only notification calls were added, and the Milestone 9 tests pass unchanged apart from one isolation line.

**9. No Milestone 11 work was started.**

**Next recommended task:** none authorized. Milestone 10 is accepted; Milestone 11 needs separate explicit user authorization and must not be started before it. *(Superseded: authorized 2026-11-11, implemented 2026-11-12; see below.)*

## Milestone 11 - Reliability and V1 Acceptance (AUTHORIZED 2026-11-11; IMPLEMENTED 2026-11-12; ACCEPTED by the user 2026-11-12 - see the status update after this section)

**1. Summary.** Validation and release-readiness only (amendment `BLAST.md` §15). The full suite was run before any change, every reliability scenario in the authorization was tested or scripted, two defects were found and corrected with the smallest change to accepted code, a supervised live end-to-end validation was completed with synthetic data and no submission, and the setup/operation/recovery/limitation documentation was written. No feature, framework, ATS provider, LLM or architectural change was made.

**2. Test commands and exact results.**
- Baseline before changes: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` → **460 passed, 1 warning in 360.65s**; `compileall -q app` exit 0. No skipped/xfail/environment-dependent tests; the only warning is the known Starlette TestClient deprecation; the 32 s `test_a_worker_timeout_after_the_claim…` is a deliberate timeout test.
- New module `tests/test_reliability.py`: 18 tests, green; with the Milestone 8/9/10 suites: `tests/test_application_tracking.py tests/test_reliability.py` → 47 passed; the combined run with execution and submission → 188 passed after the corrections.
- Final full regression after all changes: **478 passed, 1 warning in 451.94s** (line at the end of this section).

**3. Browser reliability matrix** (synthetic pages unless noted).

| Scenario | Result | Evidence |
|---|---|---|
| Normal launch/shutdown, explicit release | released; results kept after release | existing M8 tests, `test_duplicate_cancel_…` |
| Window closed before confirmation | `failed` / `browser_closed`; nothing filled; confirm refused | `test_closed_window_before_confirmation…` |
| Window closed after a completed fill | results kept, `browser_open` false, M9 preparation refused ("no longer open"), no row, no POST; tracking detail shows no window | `test_closed_window_after_completed_fill…` |
| Window closed during the final review | `failed_before_submission` / `page_not_open`; row updated; nothing claimed; 0 POSTs | `test_closed_window_during_final_review…` |
| Browser in use (fill running) | reported open; a probe never queues behind it; fill completes | `test_a_browser_in_use…` |
| Shutdown failure | `BrowserShutdownError` typed; remaining resources released; worker ends cleanly | `test_shutdown_failure…` |
| Navigation timeout (route never answers, 1.5 s) | `failed` / `browser_error` in < 30 s; released | `test_navigation_timeout…` |
| Worker timeout during page verification | `failed` / `browser_error`; no preview; released | `test_worker_timeout_during_page_verification…` |
| Worker timeout during filling | `failed`, never `completed`; overrunning step stops at the next field; no retry | `test_worker_timeout_during_filling…` |
| Network failure at start (`connectionfailed`) | `failed` / `browser_error`; released | `test_network_failure_at_start…` |
| Server process hard-killed with a browser open | 4 Playwright processes during → 0 after, immediately | `.tmp/m11_kill_check.py` |
| Restart with persisted workflows | in-flight runs `interrupted`; claimed attempt `submission_unknown`; unclaimed review `cancelled` | existing M9/M10 tests, `test_persisted_submission_unknown…` |
| Persisted `submission_unknown` after restart | viewable at `/submissions/{id}` (linked from history), reconcilable by the user only; confirm refused 409; lock freed only by `not_submitted`; run `interrupted → not_submitted` (`user_reconciled`) | `test_persisted_submission_unknown…` |
| SQLite failure after the click | in-memory `submitted`, row stays `submitting`, application locked, next start → `submission_unknown` | `test_store_failure_after_the_click…` |
| Duplicate requests/callbacks | second confirm/cancel/report idempotent or 409 | existing tests, `test_duplicate_cancel_…` |

**4. Gate and handoff matrix.** Visible CAPTCHA, password, OTP, login path, host redirect: `blocked` at discovery, fill and final review (existing tests re-run). Restricted work-authorization/protected questions: never mapped, approved or filled; listed for the user's attestation (existing + live). Unsupported combobox and date-year: manual (existing). New: custom ARIA/contenteditable control → `unsupported` from discovery through fill, untouched (`test_custom_aria_control…`); iframe field → not discovered, `iframes_not_inspected` warning reaches the final review (`test_iframe_fields…`); multi-page wizard "Next" button → final review `blocked` / `submit_control_name_unrecognized`, window kept for handoff (`test_wizard_next_button…`); invisible reCAPTCHA → warning only, surfaced on the final review (`test_invisible_recaptcha…`); network failure → `failed`. CAPTCHA/OTP are never handled, credentials never typed, state and reason codes accurate, no false success.

**5. Sensitive-data review.** No logging and no file/screenshot writes in `app/`; real database 0 rows, schema holds no values; pydantic error text withheld; pages carry no candidate values (tests + live check); `.gitignore` complete. Observations, no defect: `.tmp/` holds synthetic-data logs, drivers and four synthetic screenshots from earlier verifications; `%TEMP%` Playwright profiles predate the project; four stray `python` processes from earlier sessions were left running and reported; the documented retention process is not implemented because nothing exists to delete. Details in `findings.md`.

**6. End-to-end validation (2026-11-12, supervised).** Secondary Greenhouse test page, synthetic profile "Alex Example", no resume file, temporary stores, headed Chromium, `submit_executor.click_once` replaced by a function that raises, real routes and pages. **18/18 steps**: live `POST /jobs` (first live run: 201, `partial`, title only) → `GET /jobs/{id}` → profile validation → discovery (48 controls, 13 supported) → mapping (3 matched, 1 restricted) → review/approval (Email, Phone, LinkedIn Profile) → execution preview (no values) → fill `completed` 3/3 `filled_verified` → final review (`awaiting_final_confirmation`, one "Submit application" control, 14 unresolved required fields, warnings shown) → confirmation refusals 409/409/409 with the row untouched → cancel releases the window → history (`submission_cancelled`, technical `cancelled`, job linked) → user report stored separately → timeline. **Nothing was submitted, no click was attempted, `data/` untouched.** Live stages: job load, discovery, fill, read-back, final-review preparation, refusals, cancel. Fixture-only: the click itself, portal evidence, `submission_unknown` handling (synthetic receiver tests).

**7. Documentation.** `README.md` rewritten (setup with database/profile/resume directory; normal operation; recovery table; limitations; data handling). SOPs: `application-execution.md`, `application-submission.md`, `application-tracking.md`, `application-lifecycle.md`, `browser-and-form-discovery.md`, `job-intelligence.md`, `system-overview.md`. `BLAST.md` §15 and ticks; `task_plan.md`; `findings.md`; `progress.md`; `CLAUDE.md`.

**8. Files created or modified.** Created: `tests/test_reliability.py`; `.tmp/m11_kill_check.py`, `.tmp/live_m11_e2e.py`, result and log files in `.tmp/`. Modified code: `app/application_execution/browser_worker.py` (`probe`, pending counter), `app/application_execution/service.py` (`live_page`, `_page_alive`, `_require_browser`, cancel-on-timeout, preview discard), `app/application_submission/service.py` (`_restore`), `app/application_tracking/models.py` (`interrupted` transitions, not terminal), `app/application_tracking/service.py` (computed `terminal`), `app/templates/application_tracking/{history,detail}.html` (links). Documentation as in §7.

**9. Known limitations and unresolved items.** Worker timeouts fixed at 120 s/300 s; a store failure after the click is fail-closed via the next start; confirmation vocabulary small; the real Greenhouse confirmation page unobserved (no real submission); job extraction best-effort on Greenhouse pages (title only); comboboxes/date-year/custom/iframe controls and wizards manual; no retention process (nothing to delete). Open items for the user in `findings.md`.

**10. Confirmations.** Milestone 9 safeguards unchanged (single click, flags, digest, claim, unique index, evidence, never retry, user-only reconciliation). Milestone 10 technical-vs-report separation unchanged. No real employer application was submitted. No scope beyond Milestone 11 was implemented. V1 is **not** marked accepted; the evidence is presented for the user's decision. *(Superseded 2026-11-12: the user accepted; see the status update below.)*

**Final full regression (after all changes):** `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` → **478 passed, 1 warning in 451.94s (0:07:31)**, exit 0 (460 + 18 new; no failures, skips or xfails; the one warning is the known Starlette TestClient deprecation). `compileall -q app` exit 0.

## Status update 2026-11-12 (latest) - Milestone 11 and V1 ACCEPTED

The user formally accepted **Milestone 11 - Reliability and V1 Acceptance** on 2026-11-12. **Milestones 1-11 are formally ACCEPTED. JobCopilot V1 is ACCEPTED.**

**Accepted state (unchanged from the Milestone 11 section above):**
- Final full regression: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10 -p no:cacheprovider` -> **478 passed, 1 warning in 451.94s (0:07:31)**, exit 0; the one warning is the known Starlette TestClient deprecation (`StarletteDeprecationWarning`, httpx TestClient); no failures, skips or xfails.
- Compilation: `.\.venv\Scripts\python.exe -m compileall -q app` -> exit 0.
- Supervised end-to-end validation (2026-11-12, secondary Greenhouse test page, synthetic profile "Alex Example", temporary stores, headed Chromium, `submit_executor.click_once` replaced by a function that raises): **18/18 steps passed; no actual Submit click; nothing submitted; `data/` untouched.**
- Known limitations and unresolved observations (Milestone 11 section, items 5 and 9, and `findings.md`) are retained in full and were not resolved or waived by this acceptance: worker timeouts fixed at 120 s / 300 s; a store failure after the click is fail-closed via the next start (row stays `submitting` until then); small confirmation vocabulary; the real Greenhouse confirmation page and `submission_unknown` handling are unobserved live; job extraction on Greenhouse pages is best-effort (title only); comboboxes, date-year, custom ARIA/contenteditable and iframe controls and multi-page wizards are manual; the documented retention process is not implemented because nothing exists to delete; `.tmp/` holds synthetic-data evidence files; stale Playwright temp profiles in `%TEMP%` predate the project; four stray `python` processes from earlier sessions were reported and not touched. The open items for the user in `findings.md` remain open.
- **No real employer application has been submitted at any point in the project.**

**This acceptance record changed documentation only:** `CHATGPT_HANDOFF.md`, `task_plan.md`, `progress.md`, `findings.md`, `BLAST.md` (dated acceptance notes). No application code, tests, database schema, dependencies or runtime behavior were altered. No new feature or additional work was started.

**Next recommended task:** none. The V1 plan is complete and accepted. Any further work (for example the open items in `findings.md`, a later milestone, or a new scope) requires separate explicit user authorization before anything is started.

## Update 2026-11-17 - first/last name mapping

At the user's request, `personal_information.first_name` / `last_name` were added to the profile schema and mapped from First/Last Name labels (never split from `full_name`; preferred-name fields stay manual). This resolves the open "first/last name schema" question. Full regression: 480 passed, 1 warning. No live run since.

## Update 2026-11-17 - manual file attachments at final submission

A live Greenhouse run was blocked with `fields_removed` after the user attached a file themselves (Greenhouse replaces the file input with a filename chip). At the user's request, the Milestone 9 final inspection now tolerates a removed reviewed file field that JobCopilot did not upload to and that is not sensitive or restricted; the user must attest each one (`file_attached_by_you`). All other structure changes still block, Milestone 8 comparisons are unchanged, and block messages now name the changed fields (labels only). A JobCopilot-uploaded file whose input disappears still blocks. SOP: `architecture/application-submission.md`. No live run after the change; nothing submitted by JobCopilot.

## Update 2026-11-22 - V2 Workday support PROPOSED (not approved)

The user asked to support Workday, where most of their applications are, and chose to build it into JobCopilot. Because Workday needs sign-in, multi-page wizards and custom controls (all V1 out-of-scope items), a constitution amendment is drafted as `BLAST.md` §16 with proposed Milestones 12-16 in `task_plan.md`. Key proposal: the user signs in by hand in JobCopilot's non-persistent window; JobCopilot scans, maps, reviews and fills one wizard page at a time and never clicks Next, Save, Add or Submit on Workday; Workday submission stays manual. **Nothing is approved and no Workday code exists.** Next: the user's decision on §16, then authorization of Milestone 12 (supervised read-only reconnaissance).

## Update 2026-11-22 - Restricted-question list switched off

At the user's request the restricted question categories are dormant (`RESTRICTED_QUESTIONS_ENABLED = False` in `app/field_mapping/safety_rules.py`, `BLAST.md` §17) until the user rewrites the list. Credentials/passwords/OTP stay restricted. Full regression 507 passed, 1 warning. No live run since.

## Update 2026-11-22 - V2 approved; Milestone 12 authorized (in progress)

The user said "Start with V2 Milestone 12", recorded as approval of `BLAST.md` §16 and authorization of Milestone 12 only (supervised, read-only Workday reconnaissance). Built: `.tmp/workday_recon.py`, a supervised tool the user runs: fresh non-persistent headed Chromium, opens one URL, then never clicks, types or navigates; on each Enter it saves the Milestone 5 discovery report and Workday structural markers for the current page to `.tmp/workday_recon/` with no control values (dropdown captions redacted, URL query stripped). Synthetic leak check passed. No live Workday run yet; no `app/` code changed. Next: the user's supervised run on 1-2 Workday sites, then fixtures and `architecture/workday.md` from observed facts.

## Update 2026-11-22 - M12.1 Mavenir session in progress

The user requested M12.1 and supplied the Mavenir Workday posting `R0016290-1`. The sandboxed recon launch failed with `ERR_NETWORK_ACCESS_DENIED`; an approved network-enabled launch reached the snapshot prompt in fresh headed Chromium. Output directory: `.tmp/workday_recon/mavenir-20261122-210143/`. Awaiting the user's manual sign-in and page-ready signal; no snapshot captured yet. M12.1 remains unchecked. No application code or tests changed; M12.2–M12.3 have not started in this session.

**First snapshot update:** the user replied "ready"; `01-first-application-page.json` captured the "Start Your Application" chooser, with Apply Manually / Autofill with Resume / Use My Last Application, no application fields, no password inputs, and one uninspected LinkedIn iframe. The accepted Milestone 5 scanner reports `no_form_controls` here; the structural scan succeeded. Asked the user to choose Apply Manually, sign in if prompted, and stop at the application fields. Sign-in completion remains unverified; M12.1 is still in progress. No automated click/fill/navigation, no fixtures or SOP started.

**M12.1 completion update (supersedes the in-progress notes above):** the user confirmed application fields were visible; `02-my-information.json` reached My Information, step 1 of 5 on Mavenir. Existing scanner: `partial` / `no_form_element`, 14 supported / 4 ambiguous / 1 unsupported / 12 informational, no password inputs/iframes. Credential entry and login gates were not observed. M12.1 is checked complete for one site; M12.2–M12.3 remain unstarted. A selected dropdown answer appeared in `promptAriaInstruction`; removed from the saved JSON and excluded by the corrected `.tmp/workday_recon.py`. New local synthetic privacy check passed for 8 planted values; compilation passed. No app code/tests changed, no full regression run, no automated click/fill/upload/submission. Browser is left open for the user, but **the running recon process has the old script loaded: do not request further snapshots from it**. Future scans need the corrected script in a fresh process, with manual sign-in again. Only the chooser and My Information were observed; later wizard pages and Workday fill support remain unverified.
