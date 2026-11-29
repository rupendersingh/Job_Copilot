# JobCopilot V1 Findings and Decisions

## 2026-11-26 - M15 implementation and remaining evidence gaps

- Current Workday text filling is implemented in the existing browser after
  completed signed review and explicit fill confirmation. Page structure, safe
  URLs, step and browser revision remain bound; prior values are never overwritten.
  Immediate and final read-back are required. A check immediately before writing
  prevents a timed-out operation continuing after locator inspection.
- M15.2's static guard spans discovery, review and shared execution code. It
  detects common action aliases and scripted navigation/submission patterns;
  this is not formal verification against arbitrary dynamic code. It currently
  forbids all clicks, so future widget-specific click support must use narrow
  allowances while retaining the Next/Save/Add/Submit prohibition.
- Live Phone Device Type observations: button `phoneNumber--phoneType`,
  name `phoneType`, `aria-haspopup=listbox`; while open, `aria-expanded=true`
  and `aria-controls` reference a visible listbox with four enabled options and
  one disabled placeholder. The listbox id is generated and must not be hard-coded.
  After user-reported selection, the listbox and temporary expanded/controls
  attributes disappear. The recorded caption lengths do not establish equality
  or the exact answer. No automatic selection or live read-back is verified.
- My Information contains no date or upload controls. Dates/uploads remain
  unsupported; previously captured markup alone does not establish working handlers.
  Repeatable work/education remains deferred beyond M15.
- The old read-only recorder is sufficient for structural observations but
  deliberately redacts option/selected text. Asking the user to select was not
  enough to verify an exact answer. The improved private launcher reloads probe
  code without restarting its own browser; menu options stay in memory and
  selection checks emit booleans only. It currently handles Phone Device Type
  on My Information only, is synthetic-tested, and awaits new live readiness.
- Focused evidence: 17 static checks passed; latest fill/static run 32 passed,
  1 known warning in 51.20s; compilation and four synthetic UI checks passed.
  No M15 full regression, live automated fill or upload has been performed.
  The previous 572-pass full-suite result predates M15 changes.
- Process: regression and routine status/handoff updates require the user's
  milestone-completion confirmation. The explicit interim documentation request
  authorizes this update without marking M15 complete or starting a regression.

## 2026-11-26 — Supplied profile and pending mappings

- Source uses Windows cp1252 rather than UTF-8; canonical local profile remains
  UTF-8. Source and existing local identity/location facts compared equal without
  exposing personal values. The original source is unchanged.
- Source provides street address lines 1–2 and a text postal code. Added optional
  Location fields and exact observed aliases; line 3/local names/extension and
  consent answers are absent and remain unknown. Existing schema stays version 1.
- All 5 existing reusable answers matched source bank entries; one additional
  human-written entry was missing. Source provenance is human_written/human_picked.
  Imported that missing entry plus explicit current salary and relocation answers.
  Current salary contains only source amount/currency; no pay period inferred.
- Actual private merge: 3 address facts, 3 reusable answers, no conflicts, all
  existing facts/answers preserved. Candidate values were kept out of output,
  fixtures, screenshots and durable documentation. Original source retains all
  other unselected data; no legacy file was edited or deleted.
- Source-derived answers are proposals only. Unknown/AI authorship stays
  unverified; credentials are excluded. Workday custom dropdowns/dates/repeated
  sections remain unsupported. No live Workday interaction, fill or submission.
- The retained expected-salary preference contains the source minimum/target/
  currency; relocation also agrees. The canonical private profile produces 7
  My Information and 2 Questions matches through local intercepted fixtures,
  without filling, outputting candidate values or changing the profile.
- Final full regression: **572 passed, 1 known Starlette warning in 866.12s**,
  exit 0. Focused tests: 158 passed; two new signed-review/Questions integration
  tests passed directly (7.32s) and in the full run. Compilation exit 0.

## 2026-11-25 — Milestone 14 mapping and per-page review

- Authorized by the user. Only one new verified alias is needed: Given Name(s).
  Existing Family Name, Email/Email Address, Phone Number and City aliases apply.
  Location contains only city/region/country; no street address/postal code facts
  exist in the schema. These and local names/extension stay manual, with explanations.
- Visible fixed step markers distinguish captured pages even when they share URLs.
  My Experience repeats deferred sections; chooser/Review/unknown/Self-Identify
  steps are not accepted for review. My Information, Questions and captured
  Disclosures can reuse the existing mapper and shared review service.
- BLAST §17 supersedes old M14 page/category exclusion language: the switch stays
  dormant. No blanket Disclosures exclusion is introduced. Enabled categories and
  credential rules still refuse proposals; unsupported widgets never become eligible.
- The signed snapshot binds safe URLs, provider, step and discovered structure;
  a browser revision and read-only callback revalidate on every review operation.
  No field values are collected. Explicit rescan/close, page/gate/structure change,
  lost window or a new review invalidate and wipe decisions/artifact. A changed
  page that returns to exactly the prior structure between checks is unobserved.
- All new verification uses synthetic, locally intercepted pages. No external
  Workday login/fill/upload/navigation/submission behavior was established.
- Final full regression: 556 passed, 1 known Starlette deprecation warning in
  563.52s, exit 0. Compilation passed. Synthetic UI checked at 1280/390px with
  screenshots inspected; real-app review responses verified no-store.

## 2026-11-23 — Milestone 13 accepted

- The user reported seeing scanned Workday fields and flagged the number of
  unsupported controls. Fixtures showed that ordinary inputs were recognized and
  that dates, custom dropdowns and search widgets accounted for much of the gap.
- Corrected extra field entries from hidden dropdown helpers and the selected-items
  display. The widgets still appear with their actual support status. Authentication
  gate coverage includes a hidden OTP field adjacent to a dropdown.
- The user accepted Milestone 13 with custom controls still unsupported. The latest
  correction passed 93 focused tests with 1 known warning and compiled successfully.
  The correction takes effect at the next server start. Milestone 14 is unstarted.

## 2026-11-23 - M13 live opening failure and runtime correction

- Reproduced the reported failure with the supplied public Mavenir Workday URL.
  Headed Chromium started, then navigation raised `ERR_NETWORK_ACCESS_DENIED`
  under the sandbox-started server. Failed navigation closed the browser and the
  generic error did not distinguish the cause.
- The same URL loaded with network permission (no login/interaction). Restarted
  only the verified JobCopilot listener on port 8000 with network permission.
  Health and the actual Open route returned 200; session left open for the user.
  PowerShell Stop-Process failed; a verified-PID Python restart succeeded.
  No network/browser security or authentication settings were changed.
- Added fixed safe errors for browser launch, denied network navigation and
  other navigation failures. Four tests verify cleanup, lock release and no
  private-text echo. Focused discovery/service checks: 33 passed, 1 known warning
  in 26.61s; compilation passed. Full regression not repeated for this error change.
- This verifies external posting navigation only. No login, field scan, filling,
  submission or credential use; M12 evidence gaps remain.

## 2026-11-23 - Milestone 13 current-page discovery

- Authorized by the user after M12 acceptance; implemented, awaiting acceptance.
  `/discovery-browser` opens one temporary headed Chromium page; the user signs
  in and navigates manually, then triggers read-only discovery without a reload.
  The existing browser worker owns Playwright on its thread across requests.
- Provider detection uses hostname suffix boundaries. The opening host anchors
  scan identity; different hosts block. Workday labels come from associated
  labels/legends, excluding selected captions, instructions and errors. Query,
  fragment and Workday title are omitted. Fields' current values are not read.
  Custom dropdown/date/search/upload and unobserved native selects remain
  unsupported. No Workday mapping/filling, navigation or submission was added.
- Verified on five accepted sanitized fixtures, simulated gates, cross-host
  changes, closed windows, repeated scans, UI validation and transient storage.
  Greenhouse current-page discovery matches the existing scanner. Playwright
  supplies null for an omitted evaluate argument; the new boolean expression
  explicitly coerces it so the original Greenhouse scan contract stays valid.
- Final focused tests: 24 passed, 1 warning in 17.02s. Full regression:
  531 passed, 1 known Starlette warning in 437.74s. Compilation passed.
  Synthetic UI routes and screenshot passed and were visually checked.
  No live Workday login or scan, no new live gate/option/date/upload evidence,
  no credentials used or saved, and no submission. M12 gaps remain.

## Verified baseline — 2026-11-07

- JobCopilot V1 is a local-first, single-application assistant for Greenhouse application pages.
- Its purpose is to prepare an accurately reviewed form from verified candidate facts; the user performs final submission.
- Python 3.11, FastAPI, Playwright with Chromium, Pydantic, and SQLite are the V1 technical baseline.
- Candidate facts are a local, user-maintained source of truth. Unknown or ambiguous values remain visible and are never invented.
- Browser read-back is the source of truth for whether a field was actually populated.
- Human approval is required before any field is filled. CAPTCHA, OTP, login, account creation, password fields, ambiguous required fields, unsupported controls, and uncertain browser state require a handoff.
- V1 excludes automated final submission, credential handling, access-control bypasses, bulk/concurrent runs, additional ATS providers, and LLM integration during the foundation.

## Approved architecture decisions — 2026-11-07

1. **UI:** FastAPI + Jinja2 + HTMX local server-rendered UI. React and other frontend frameworks are out of scope for V1. *HISTORICAL, superseded 2026-11-10: UI architecture decision (current, 2026-11-10): FastAPI + Jinja2 plain HTML forms (POST then redirect). HTMX is not used and must not be introduced in V1 without separate approval.*
2. **Candidate profile:** local YAML profile with personal information, location, professional summary, employment history, education, skills, certifications, online profiles, resume references, reusable answers, and application preferences. Pydantic validates it (implemented in Milestone 4). Candidate facts must be user-supplied or explicitly verified; AI-generated content is unverified until approved.
3. **Retention:** profiles and resumes remain until explicitly deleted; application history remains until manually deleted; screenshots, evidence, and logs are retained for 30 days; successful temporary files are deleted after processing; failed-run temporary files are deleted after 7 days. Cookies, passwords, OTPs, and authentication sessions are never persisted. Private data remains local and excluded from version control.

## Deferred decision

- LLM provider selection is intentionally deferred. It does not block the foundation milestone.

## Current implementation gate (updated 2026-11-09)

- Milestones 1–4 are complete within the local verification boundary. Do not begin Milestone 5 (Greenhouse form discovery) until the user explicitly authorizes it.

## Task 0 boundaries (historical, 2026-11-07; superseded by Milestones 1–4)

- At Task 0, no source code, browser automation, field mapping, LLM integration, or submission workflow had been implemented.
- At Task 0, no environment, dependency, browser, API, or SQLite handshake had been performed.

## Milestone 1 verification — 2026-11-07

- A Python 3.11 virtual environment exists at `.venv` and installed the deliberately bounded FastAPI, Uvicorn, HTTPX, and pytest dependencies from `requirements.txt`.
- The minimal local application exposes `GET /health` and returns HTTP 200 with `{"status":"ok"}`.
- The automated health-endpoint test passed. Browser, ATS, profile, persistence, and application-workflow logic remain out of scope until a later authorized milestone.
## Milestone 2 verification - 2026-11-07

- Playwright 1.64.1 and its Chromium runtime installed successfully in `.venv`.
- `app.browser.browser_session.BrowserSession` launches an isolated temporary Chromium context, captures a page title and final URL, and releases context, browser, and Playwright resources on exit. It neither creates a persistent profile nor stores cookies or credentials.
- The deterministic `data:`-page browser tests and the existing health test passed: `3 passed, 1 warning in 7.09s`.
- The public-page handshake to `https://example.com/` failed with `net::ERR_NAME_NOT_RESOLVED`. The browser launched correctly, and the failure was surfaced as `BrowserNavigationError`; public external navigation is not verified in this environment.
- Form discovery, ATS interaction, profile loading, persistence, and submission remain out of scope.

## Public-page navigation investigation - 2026-11-07

- The application environment (`.venv\\Scripts\\python.exe`) failed `socket.getaddrinfo('example.com', 443)` with `socket.gaierror: [Errno 11001] getaddrinfo failed` before an HTTPS request could be made.
- `nslookup example.com` timed out against the configured Wi-Fi resolver at `192.168.1.1`. A direct lookup using `1.1.1.1` also timed out.
- ICMP to `1.1.1.1` succeeded, while outbound TCP connections to `1.1.1.1:53` and `1.1.1.1:443` failed. This is consistent with a local router/network or outbound-security policy that permits ICMP but blocks required DNS and web traffic.
- The Python environment has no proxy variables; Python reports no configured proxy; WinHTTP is direct; Windows user proxy settings are disabled; and no Chromium policy key was present. `BrowserSession` also supplies no proxy or persistent-profile configuration.
- A final Playwright recheck still raised `BrowserNavigationError` for `https://example.com/`. The failure is therefore not caused by the JobCopilot browser configuration.
- No network, DNS, proxy, or browser-security settings were changed. Network restoration requires an authorized local-network or security-policy change outside this project.
- The user-supplied Greenhouse URL `https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us` was opened only for the external navigation handshake. Playwright reported `net::ERR_NETWORK_ACCESS_DENIED`, confirming that this execution environment denies Chromium external network access; no form discovery, extraction, filling, or submission was attempted.
## System default browser verification - 2026-11-08

- Google Chrome, the system default browser, successfully loaded the user-supplied Greenhouse URL: `https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us`.
- The verified page title was `Job Application for Lead QA Engineer at VML/WPP Enterprise Solutions`.
- The page displayed the `Lead QA Engineer` role, location `New Delhi, Delhi, India`, job content, and the public application form.
- No login, form entry, file upload, submission, or other mutation was performed. Chrome displayed a reCAPTCHA connectivity notice, but public page navigation itself succeeded.
- This passes the public-page navigation criterion in the system browser. The separate Codex Playwright execution environment remains blocked by `ERR_NETWORK_ACCESS_DENIED`.

## Milestone 3 verification - 2026-11-08

- Job intelligence now has typed Pydantic contracts, deterministic HTML parsing, a transient Playwright page reader, and minimal local SQLite persistence.
- The approved fields are extracted only from explicit semantic markup: company name, title, location, experience requirements, required skills, responsibilities, and employment type. Missing values remain unknown and conflicting scalar values are reported as ambiguous; no fact is inferred.
- `POST /jobs` accepts one absolute HTTP(S) URL, reads content through the page reader, normalizes it, saves it, and returns the persisted typed record. `GET /jobs/{job_id}` retrieves the stored record.
- Raw HTML, cookies, credentials, screenshots, and browser state are not persisted. The local SQLite job history contains only structured job facts, status, timestamps, and concise extraction issues.
- `.\\.venv\\Scripts\\python.exe -m pytest -q` passed: `10 passed, 1 warning in 5.18s`. Coverage includes valid, missing, ambiguous, and malformed markup; SQLite round-trip; typed API validation/load/retrieval; and transient local `data:`-page reading.
- The isolated Codex Playwright environment still denies external HTTP(S) navigation. Consequently, public URL extraction is implemented but not verified here; only deterministic local `data:` page reading and fixture parsing were verified. The existing FastAPI/Starlette TestClient deprecation warning remains non-blocking.

## Milestone 4 verification - 2026-11-08

- `app.candidate_profile.models` implements the approved version-1 YAML profile contract with Pydantic models for every approved top-level section. Profile structure is required; individual contact and optional candidate facts may remain absent rather than being inferred.
- `app.candidate_profile.service.ProfileService` loads and validates local YAML, reports missing files, malformed YAML, non-mapping documents, and validation errors distinctly, and atomically saves only fully validated profiles.
- Explicit updates are deep-merged into a previously valid profile, preserving untouched candidate facts. A failed validation happens before any write, so existing information is not silently replaced or discarded.
- Every profile model rejects unknown fields. This blocks accidental storage of passwords, OTPs, browser sessions, and unapproved fields. Resume references remain local file paths only.
- Reusable answers record provenance and verification status. An `ai_generated` answer cannot be marked verified; it must be represented as `user_verified` only after explicit approval outside this storage layer.
- The fictional `candidate_data/profile.example.yaml` contains only `null`, empty arrays, and placeholders. `.gitignore` excludes `candidate_data/profile.yaml` and `candidate_data/resumes/`.

## TestClient/socket-pair investigation - 2026-11-09

- The reported FastAPI/Starlette `TestClient` hang is not reproducible in the current Windows environment. A direct CPython `socket.socketpair()` call completed, and `TestClient(app).get("/health")` returned HTTP 200 with `{"status": "ok"}`.
- The apparent direct-probe hang was attributable to the diagnostic pattern: a default `threading.Timer` is non-daemon and keeps the Python process alive after `socket.socketpair()` has returned. The probe printed its successful completion before the timer fired. A daemonized, cancelled timer verified the socket pair exits normally.
- The complete suite is reliably run with `.\.venv\Scripts\python.exe -m pytest -vv --durations=10`; it completed with `18 passed, 1 warning in 4.42s`.
- Installed versions: CPython 3.11.5 (64-bit), FastAPI 0.162.0, Starlette 1.10.0, HTTPX 0.28.1, pytest 8.4.2, and AnyIO 4.16.0. `pip check` reported no broken requirements. FastAPI declares `starlette>=0.46.0`; Starlette declares `anyio<5,>=4.0.0` and its optional full extra bounds HTTPX to `>=0.27.0,<0.29.0`, which includes the installed HTTPX version.
- Therefore this is neither a dependency-compatibility defect nor a current Windows socket/runtime blocker. The sole remaining warning is Starlette's deprecation notice for its legacy `httpx` TestClient path; it did not affect execution. No dependency or application-code change was made.

## Documentation consistency review - 2026-11-09

- **Playwright public-page gap:** Milestone 2's BLAST.md step "open a known public test page" was satisfied only by a manual check in system Google Chrome. Playwright has never loaded a public page in this environment. `task_plan.md` and `BLAST.md` now show this step as unverified rather than complete. No user waiver has been recorded.
- **Implemented layout:** code is organized by feature package (`app/browser/`, `app/job_intelligence/`, `app/candidate_profile/`) with flat `tests/` files, not the layer folders proposed in BLAST.md §3.2. This is recorded in BLAST.md §3.2 as a deviation, not an approved change.
- **Job record status values:** the conceptual BLAST contract shows an initial `extraction_status: "pending"`. The implementation creates a record only after extraction, so it allows only `complete`, `partial`, and `failed`. `architecture/data-contracts.md` documents this.
- **SQLite handshake:** create and read are verified through `JobRepository`; update is not yet implemented or tested.
- **Open Milestone 5 decisions:** no Greenhouse test pages have been agreed. The discovered-field ID format `field_<run_id>_<sequence>` depends on application runs, which are scheduled for Milestone 8. A reCAPTCHA notice was observed on the user-supplied Greenhouse page, and resume file-upload controls are not on the supported-control list.

## Milestone 5 test page decision - 2026-11-09

- The user agreed on `https://job-boards.greenhouse.io/vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us` as the Milestone 5 discovery test page. The same page loaded manually in system Chrome on 2026-11-08 and showed a reCAPTCHA connectivity notice. Playwright cannot reach it from the current environment, so live discovery requires a user-supervised run or a locally saved copy of the page. *(Superseded on 2026-11-09: see "Milestone 5 live Playwright observation" below.)*

## Milestone 5 decisions - 2026-11-09

- **Transient discovery (user decision):** discovery results stay in memory for the active request only. They are never written to SQLite, JSON/YAML files, logs, screenshots, or DOM snapshots. Identifiers are `discovery_<uuid4 hex>` and `field_<discovery_id>_<sequence>`, unique only within one discovery. Persistent run storage is deferred to Milestone 8.
- **Test pages (user decision):** primary is the VML/WPP Greenhouse page above. A secondary public Greenhouse page with a different form structure is approved in principle, but its URL has not been supplied and none is recorded in the project documents.
- **No UI in Milestone 5:** the acceptance criteria do not require a user-facing screen, and Jinja2 is not installed. The triggers are `POST /form-discoveries` and the supervised CLI `python -m app.form_discovery`. The approved Jinja2/HTMX UI remains planned for Milestone 7.

## Milestone 5 implementation - 2026-11-09

- `app/form_discovery/` implements read-only discovery:
  - `models.py`: contracts.
  - `dom_scan.py`: one `page.evaluate`; never reads control values.
  - `builder.py`: pure-Python gates, labels, required state, grouping, and statuses.
  - `service.py`: one-at-a-time lock and error-to-report translation.
  - `__main__.py`: CLI.
- `BrowserSession.inspect_page(url, inspector)` was added. It always closes the page. No other browser lifecycle behavior changed.
- Requests must be on `greenhouse.io` or a subdomain. Concurrent discoveries are refused (HTTP 409) rather than queued.
- **Required state is evidence-based:** `required` comes from the native `required` attribute or `aria-required="true"`. `optional` comes from `aria-required="false"` or an explicit "optional" label. An asterisk alone gives `visually_indicated`, which is not treated as required. No evidence gives `unknown`.
- **Invisible reCAPTCHA is a warning, not a gate** (`captcha_present_invisible`), because it does not prevent read-only inspection. A visible challenge or widget blocks. *This classification is a proposal awaiting user confirmation.*
- Playwright's sync API allows only one running instance per thread. Tests that start their own sessions therefore live in `tests/test_form_discovery_service.py`, separate from the module-scoped shared session in `tests/test_form_discovery.py`.

## Milestone 5 live Playwright observation - 2026-11-09

- The Playwright environment **reached the external network** on 2026-11-09. This contrasts with the earlier `ERR_NETWORK_ACCESS_DENIED` and DNS failures. The network change was not investigated, and no network, proxy, or browser settings were modified.
- **Not user-supervised.** `python -m app.form_discovery <primary URL>` was run twice, headless and read-only, by the coding agent, without user supervision. Both runs returned `partial`, with the title "Job Application for Lead QA Engineer at VML/WPP Enterprise Solutions" and no redirect, gate, or navigation error.
- **The first run exposed three discovery defects, now fixed and covered by fixtures:**
  1. Greenhouse's custom dropdowns place a `required` helper input (`aria-hidden="true"`, `tabindex="-1"`) beside each combobox. These were reported as unlabeled required text fields; they are now `informational` (`aria_hidden_helper`).
  2. reCAPTCHA's `g-recaptcha-response` textarea is now `informational` (`captcha_response_field`).
  3. File inputs labelled "Attach" now take their `role="group"` label ("Resume/CV", "Cover Letter").
- **Second run (after the fixes):** 41 controls, giving 12 supported, 0 ambiguous, 8 unsupported, and 21 informational; page warnings `captcha_present_invisible` and `iframes_not_inspected` (1 iframe).
  - Supported: First Name, Last Name, Email, Phone, Resume/CV (required), Cover Letter (optional), LinkedIn Profile, Website / Link to portfolio, Website Password (if applicable), desired salary, notice period, and WPP brand affiliation.
  - Unsupported (`options_not_accessible`): Country and six required screening-question comboboxes. Their options are not in the DOM without interaction. Two hidden phone-widget country-search controls were also reported unsupported.
- The field structure was identical across both runs apart from the three corrected classifications. This is repeatability evidence, pending user-supervised confirmation.
- **Milestone 6 note:** "Website Password (if applicable)" is a text input, not a password input, so it is not a gate. It must never be sourced from candidate data, because V1 does no credential handling.
- **Combobox options:** most Greenhouse screening questions are comboboxes. Discovering their options would need interaction (opening the dropdown), which is outside Milestone 5's read-only scope. This is an outstanding decision for Milestones 6 and 7.

## Milestone 5 supervised live verification - 2026-11-09

The 2026-11-09 unsupervised observation above is preserved as history. **The supervised results below are the latest evidence** and supersede its 41-control figure.

### Page A - primary (VML/WPP, `.../vmlenterprisesolutions/jobs/8441196002?gh_src=d228ed692us`)

- The user supplied a supervised, headed result: 37 controls, 12 supported, 0 ambiguous, 6 unsupported, 19 informational, status `partial`.
- The coding agent reproduced it three times with identical counts: headed twice and headless once. After the credential rule below, the same run gives 11 supported + 1 restricted.
- 13 of the 19 informational controls are buttons and 6 are `aria_hidden_helper` inputs.
- The 6 unsupported controls are all comboboxes with `options_not_accessible`: Country, How did you hear about us?, work authorization, future sponsorship, current WPP employee, and WPP agency in the past 10 years.
- Required: First Name, Last Name, Email, Phone, Resume/CV, desired salary, notice period, and all 6 comboboxes. Optional: Cover Letter, LinkedIn, Website, Website Password, and WPP brand.
- Missing labels on answerable fields: 0. The 6 unlabeled controls are informational helpers.
- Page issues in these runs: none, so no CAPTCHA indicator and no iframe warning.

### Page B - secondary (Guidepoint, `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`)

- Supervised, headed, read-only CLI run: exit 0, status `partial`, title "Job Application for Survey Data Automation Specialist at Guidepoint", no redirect. Counts: 44 controls, 13 supported, 0 ambiguous, 9 unsupported, 22 informational. A headless re-run gave the same counts.
- Of the 22 informational controls, 16 are buttons (Apply, Create alert, Autofill my application, and so on) and 6 are `aria_hidden_helper` inputs.
- The 9 unsupported controls are 7 comboboxes (Country, Location (City), School, Degree, Discipline, right to work in India, US shift coverage) and 2 `unsupported_control_type` inputs ("Start date year", "End date year").
- Required: First Name, Last Name, Email, Country, Phone, Location (City), Resume/CV, Degree, Discipline, right to work, remuneration, start availability, US shift coverage, "Yes" checkbox, and two tool and workflow textareas. Optional: Preferred First Name, School, both date years, LinkedIn, and How did you hear.
- Missing labels on answerable fields: 0. The 6 unlabeled controls are informational helpers.
- Page issues: none.
- A lone required checkbox is labelled only "Yes" (`label_for`). Its question text is outside the control's label evidence, so a future mapper must treat it as needing human review. This is recorded, not changed.

### Comparison

| Measure | Primary (VML/WPP) | Secondary (Guidepoint) |
|---|---|---|
| Controls | 37 | 44 |
| Supported | 12 (11 after credential rule) | 13 |
| Ambiguous | 0 | 0 |
| Unsupported | 6 | 9 |
| Informational | 19 | 22 |
| Restricted (new) | 1 | 0 |
| Comboboxes | 6 | 7 |
| File inputs | 2 (Resume/CV required, Cover Letter optional) | 1 (Resume/CV required) |
| Textareas | 0 | 3 |
| Checkboxes | 0 | 1 |
| Missing labels (answerable) | 0 | 0 |
| Discovery errors | 0 | 0 |
| Page issues | none | none |

Structural differences:
- Page B has a structured education block, an "Autofill my application" button, a location autocomplete, and "Add another" buttons.
- Page B has free-text questions as textareas, and Page A uses single-line text inputs for them.
- Page B's date-year inputs are an unsupported control type.
- Page A has a Cover Letter upload and a credential-like field. Page B has neither.
- Both pages use the same combobox-plus-aria-hidden-helper pattern. Both label native controls through `aria-label` or `aria-labelledby`.

### Field-count inconsistency - resolved

- Earlier records conflict. The unsupervised run found 41 controls: 12 supported, 8 unsupported, 21 informational. The 2026-11-09 text said "Country plus six screening comboboxes plus two hidden phone-widget controls", which is 9, not 8.
- Three coding-agent runs on the same URL today (headed twice, headless once) and the user's supervised run all gave 37 controls, 6 unsupported, and 19 informational.
- The 4-control difference is 2 unsupported plus 2 informational. The exact controls cannot be identified because the earlier JSON was not kept (discovery is transient by decision). **Hypothesis, unverified:** the live page content or late-loading widgets (phone widget, reCAPTCHA) differed between runs.
- Decision: 37 is the latest supervised and reproduced result. The 41 figure is historical and is not reproducible now. No code change was made for this.

### Safety classification: "Website Password (if applicable)"

- It is a `type="text"` input, so the `password_field` gate does not fire.
- New deterministic rule (builder): any label candidate, `name`, or `id` containing `password`, `passcode`, or `passphrase` marks the field `sensitive: true`, adds issue `credential_field`, and sets status `restricted`. The rule fails closed and may over-match.
- `restricted` is a new field status with a matching `summary.restricted` count. This is deliberately not `supported`, so a later filter on `supported` cannot pick the field up.
- Its value is never read. A browser test types a value into such a field and asserts the report never contains it.
- Milestone 6 must not map it, and Milestone 7 must never fill it.
- Re-run on the live primary page after the change: the field shows `sensitive`, `restricted`, and `credential_field`, and the summary is 11 supported, 0 ambiguous, 6 unsupported, 19 informational, 1 restricted.

### Classification decisions

- **Invisible reCAPTCHA** is a `warning` (`captcha_present_invisible`) and not a gate, with its response textarea reported as informational. Nothing is clicked or solved. The user did not object to this proposal, but no explicit confirmation is recorded: **still awaiting user confirmation**.
- **Detection is timing-dependent.** The scan waits only for `load`. Earlier unsupervised runs saw the CAPTCHA warning and 1 iframe. All three later agent runs saw none; the user's supervised JSON was not available to check. A report with no CAPTCHA issue therefore does not prove there is no CAPTCHA. Proposal, **not implemented**: a bounded extra wait before scanning. It needs a decision because it changes timing behavior.
- **Combobox options remain undiscovered.** Opening a dropdown is interaction and is outside read-only scope. It needs separate authorization in a future milestone.
- **Unsupported and uncertain fields stay visible.** Nothing is hidden or reclassified to improve counts.

## Milestone 5 closure - 2026-11-09 (user acceptance and final decisions)

The user accepted Milestone 5 with documented limitations. Everything above is preserved as history.

### Approved decisions

- Invisible reCAPTCHA is a warning and a visible challenge blocks (confirmed; previously a proposal). CAPTCHA is never solved, bypassed, or clicked, and no warning is not proof of no CAPTCHA.
- A passive pre-scan wait of at most 2 seconds (`PRE_SCAN_WAIT_MS`) precedes the DOM scan. Callers can shorten it, never lengthen it. Implemented in `dom_scan.scan_page`.
- Comboboxes and date-year inputs stay `unsupported` and need manual handling. No interaction-based discovery in this milestone.

### Result of the wait on the live pages (agent run, headed, read-only)

| Page | Before wait (user-accepted, supervised) | After wait (latest) |
|---|---|---|
| Primary (VML/WPP) | 37 controls: 11 supported + 1 restricted, 0 ambiguous, 6 unsupported, 19 informational, no page issues | **41 controls**: 11 supported, 0 ambiguous, 8 unsupported, 21 informational, 1 restricted; warnings `captcha_present_invisible`, `iframes_not_inspected` |
| Secondary (Guidepoint) | 44 controls: 13 supported, 0 ambiguous, 9 unsupported, 22 informational, no page issues | **48 controls**: 13 supported, 0 ambiguous, 11 unsupported, 24 informational; same two warnings |

- The wait adds the same 4 controls on each page: the phone widget's hidden "List of countries" listbox (`custom_control`, `not_visible`, unsupported), one extra combobox, one extra button, and the reCAPTCHA `g-recaptcha-response` textarea (informational).
- **This resolves the earlier open hypothesis:** the unsupervised 41-control result came from late-loading widgets. The 37 figure was the page before those widgets rendered. Neither run was wrong; the scan timing differed.
- The user's figures (37 and 44) are accurate for the scan before the wait. The latest default behavior produces 41 and 48. Both are recorded; the post-wait numbers are the current ones.
- The supervised user run of the post-wait code was not performed; the post-wait numbers come from agent-run headed discovery.
- The invisible-CAPTCHA warning now appears on both pages, which the earlier supervised runs missed.

### Accepted limitations

- Custom combobox options are not discovered.
- Date-year inputs are unsupported.
- Only the main frame is inspected.
- Multi-page wizards are unsupported.
- Invisible CAPTCHA detection is timing-dependent despite the bounded wait.
- Credential fields are restricted and cannot be mapped or filled.
- A lone checkbox may be labelled only "Yes" (question text is outside its label evidence).

## Milestone 6 field mapping - 2026-11-09 (authorized by the user; awaiting acceptance at the time; ACCEPTED 2026-11-09)

### Verified discoveries

- **The real profile schema differs from the examples in the authorization.** `personal_information` has only `full_name`, `email`, `phone` (no first/last name); `online_profiles` is a list of `{label, url}`; the preferences are `salary_expectations` and `notice_period` (not `expected_salary`); `work_authorization` and `requires_sponsorship` exist as profile facts. No schema field was added. First Name / Last Name are therefore `manual_required` with an explicit "schema has only full_name; never split" explanation.
- **Pydantic `ValidationError` text echoes input values.** A profile validation message can contain candidate data, so `FieldMappingService` withholds load-error details (HTTP 409 generic message, `from None`), and tests assert a synthetic secret never appears in the error or response.
- `HttpUrl` values are proposed in Pydantic's canonical string form (for example a bare domain gains a trailing slash).

### Decisions made within the authorization

- Status set: `matched`, `manual_required`, `unmapped`, `restricted`, `unsupported`, plus `informational` so hidden inputs, buttons, and CAPTCHA response fields are listed rather than dropped. Discovery-ambiguous fields, duplicate labels, and conflicting sources are `manual_required`.
- Confidence: exact canonical label = `high`; exact approved alias = `medium`; exact question match to a verified reusable answer = `high`; anything unmatched = `none`.
- Restricted checks run before the control-type check, so a restricted combobox is reported `restricted`, not `unsupported`. Option labels are scanned only for demographic categories. The registry is deliberately broad (a false positive costs one manual answer).
- Supplied `work_authorization` / `requires_sponsorship` facts are never mapping sources; registry validation fails at import if an alias is restricted or uses a forbidden source.
- Resume mapping names a `resume_references` entry by label (artifact reference); the local path is not echoed and file existence is left to Milestone 7.
- No UI was built: the acceptance criteria require explicit statuses, and the report's `explanation`, `match_basis`, and `candidate_source_path` carry the "why". The review UI belongs to Milestone 7.

### Open items for the user

- Whether to add `first_name` / `last_name` to the profile schema (would need an approved schema change; not done).
- Whether Milestone 7 should map `willing_to_relocate` or other booleans to yes/no controls (not mapped now).

## Milestone 7 human review and approval - 2026-11-09 (authorized by the user; awaiting acceptance at the time; ACCEPTED 2026-11-10)

### Verified discoveries

- **No signing mechanism existed.** Searching BLAST.md, the SOPs, and the code found no token, HMAC, or secret handling to reuse, so a new local HMAC-SHA256 approval token was introduced using the standard library only. The key is `secrets.token_bytes(32)` per service instance, so a process restart makes every outstanding approval unverifiable (requirement: restart invalidates approvals).
- **`jinja2` was not installed**, although Jinja2 is in the approved stack. It was installed (3.1.6) and added to `requirements.txt` as `jinja2>=3.1,<4.0`. `python-multipart` was deliberately not added: form bodies are parsed with `urllib.parse.parse_qs`.
- **`MappingReport` has volatile fields** (`mapping_id`, `mapped_at`). The snapshot digest excludes them, so re-mapping unchanged inputs yields the same digest (tested).
- **A starlette `TestClient` and `Origin` header:** the TestClient sends no `Origin`, so the same-origin guard passes API clients and tests; browsers always send one on form posts.

### Decisions made within the authorization

- **Eligibility:** only Milestone 6 `matched` results can be approved, rejected, corrected, or marked manual. Every other status is shown with its reason and needs no decision. Eligibility is re-checked on every decision with overlapping guards (restricted, informational, unsupported or non-fillable control, non-supported discovery status, non-matched, blank value, missing source).
- **Corrections only on matched fields.** A field with no proposed value (for example a missing phone) stays manual even though a user could supply a value; allowing that would blur "missing values require manual handling". Left as an open item below.
- **Review states:** `pending`, `partially_reviewed`, `complete`, `invalidated`, `expired`. `complete` means the review was sealed and an artifact issued; an all-resolved but unsealed review reports `partially_reviewed` with `ready_to_complete = true`.
- **One live review.** Starting a review supersedes the previous one (BLAST: one application at a time).
- **Whole-profile fingerprint** (conservative): any profile change invalidates, relevant to the form or not.
- **Mapping-rules version** is computed from the alias registry, schema-gap labels, restricted rules, forbidden sources, and a review revision constant, so editing a rule invalidates outstanding approvals without anyone remembering to bump a version. It reads `safety_rules._RULES` (private) read-only; no Milestone 6 code was changed.
- **Verification failures are HTTP errors** (403 tampered, 404 unknown, 409 invalidated or not complete, 410 expired) so a consumer that only checks the status code cannot mistake a failure for success.
- **Expiry:** absolute 60-minute TTL; expired and invalidated sessions are wiped and kept as small tombstones for 1 hour (max 20); cleanup is lazy.
- **UI:** plain server-rendered forms with POST-redirect-GET, no JavaScript. HTMX would need a vendored script file, which was not authorized as a new asset; adding `hx-boost` later needs no server change.
- The milestone numbering in `BLAST.md` section 9 (7 = review and filling, 8 = tracking) differs from the user's authorization (7 = review, 8 = filling). A dated note was added to BLAST.md; later milestones were not renumbered.

### Mutation checks (agent run, throwaway edits restored afterwards)

- Skipping revalidation fails 2 tests; skipping the signature check fails 15 tests. Removing the restricted-field guard from the eligibility function fails 1 test only, because the later `status != matched` guard still refuses the decision (the guards overlap by design; only the message differs).

### Open items for the user

- Whether a user may type a value for a field with no proposed value (currently manual only).
- Whether HTMX should be vendored (and which version) for progressive enhancement. *HISTORICAL: resolved 2026-11-10; plain forms retained, HTMX not used in V1 without separate approval.*
- Numbering of the milestones after 7 (filling, tracking, reliability).
- Whether the discovery report should be signed or fetched server-side in a later milestone, so an approval can prove the report came from the live page.

## Milestone 7 acceptance and UI verification - 2026-11-10

- **Milestone 7 ACCEPTED by the user (2026-11-10).** Historical findings above are unchanged.
- **Browser UI verification:** 61/61 checks passed (headless Chromium, real app served by uvicorn, synthetic profile and discovery report; no real candidate data). The first run was 58/61; all three failures were driver mistakes (CSS-capitalized badge text, wrong artifact key in the tamper request, deliberate 4xx responses counted as console errors), not application defects. No application code changed.
- **Decision (UI architecture):** Jinja2 plain forms (POST then redirect) are retained. HTMX is not used and will not be introduced in V1 without separate approval. This supersedes the earlier open question about vendoring HTMX for Milestone 7. (The "Jinja2 and HTMX" wording in older notes describes the originally approved stack, not what was built.)
- **Full regression:** 289 passed, 1 warning (the known Starlette TestClient deprecation).
- **Limitations that remain documented and in force:** only matched fields can be corrected; the whole-profile fingerprint invalidates on any profile change; the discovery report is client-supplied and unsigned, so an approval proves what the user reviewed, not that it came from the live page; reviews are in-memory only (60-minute TTL, lost on restart, per-process signing key); one live review at a time; the restricted registry is label-based, so human review is the backstop; the UI check covered headless Chromium on Windows in light theme only, and expiry and mapping drift were simulated with a test clock and a drift flag; no live end-to-end run against a real Greenhouse form was performed.

## Status reconciliation - 2026-11-10 (documentation only)

- Current status: Milestones 1-7 accepted (Milestone 6 on 2026-11-09, Milestone 7 on 2026-11-10). **Milestone 8 - Application Form Filling: NOT AUTHORIZED.**
- UI architecture decision (current, 2026-11-10): FastAPI + Jinja2 plain HTML forms (POST then redirect). HTMX is not used and must not be introduced in V1 without separate approval. Earlier statements of "Jinja2 + HTMX" in findings.md, BLAST.md, task_plan.md, CHATGPT_HANDOFF.md, CLAUDE.md and architecture/system-overview.md are the original approved plan and are historical where they conflict.
- Numbering: BLAST.md and task_plan.md still list "Milestone 8 - Application tracking" (original numbering). The user's "Milestone 8 - Application Form Filling" is the controlled-filling scope split out of the original Milestone 7. Renumbering is not decided.
- Phrases such as "awaiting acceptance" in older dated entries describe the state at that date and are superseded by the above.

## Milestone 8 application form filling - 2026-11-10 (authorized by the user; awaiting acceptance)

### Verified discoveries

- **Playwright's sync API is thread-bound**, and FastAPI serves requests on different threads, while the filled page must stay open across the preview, the confirmation and human inspection. A dedicated worker thread (`browser_worker.py`) owns the `BrowserSession` for one operation; request threads submit callables to it. Routes run the blocking calls with `run_in_threadpool` so a cancel can arrive during filling.
- **Field ids are run-specific.** The live discovery assigns new ids, so results and operations are keyed by the approved field id and pages are compared by structural signatures (an early test run skipped every field as `changed_since_preview` because live ids were used; fixed).
- **The review service already verifies inside the new accessor**, so `approved_discovery` alone fails closed on a bad artifact; the explicit `verify` call in the gate is redundant defence (a mutation that removed it was not caught, by design).
- **Chromium follows a fulfilled 3xx internally and the redirected request bypasses Playwright routing**: a routed 302 to another host reached the real network (an unexpected Greenhouse `?error=true` URL appeared in a debug run, and a non-resolvable host gave `ERR_NAME_NOT_RESOLVED`). Tests therefore never rely on 3xx: a changed location is simulated with `history.replaceState`, and the cross-host redirect verdict is tested on a synthetic scan.
- **Playwright `fill` fires `input` but not `change`** until blur; the late-mutation test listens to `input`.
- **The mapper proposes no checkbox values** (no alias target allows `checkbox` or `checkbox_group`), so checkbox support is dormant; it is tested through a patched mapper that goes through the real review and approval.
- **A restricted field named in an approval aborts the whole operation** (`approved_field_restricted`) because the structure comparison runs before planning; the planner's own restricted check is a second layer, unit-tested via `ineligibility`.

### Decisions made within the authorization

- **No candidate values in any execution view or log** (the user saw them in the Milestone 7 review). The preview shows labels, control types, actions, and for an upload only the filename.
- **Resume upload is supported** because `resume_references` already exists and the Milestone 6 mapper already produces `resume_references[0]` as an artifact reference. Safe resolution: relative path, no `..`, inside `candidate_data/resumes`, extension within the input's `accept` and a document-only set, size at most 10 MB, hash re-checked after the preview, separate `confirm_upload`. No schema change.
- **Strict structural comparison:** any answerable-field change aborts the whole operation; informational fields (hidden, buttons, CAPTCHA response helpers) are excluded as volatile.
- **Headed browser in the real app** (`BrowserSession(headless=False)`) because the window is left open for the user; tests use headless sessions.
- **Operations are transient** (last 5 remembered; candidate values dropped on every terminal state); starting a new operation releases an idle one and is refused while one is filling.
- Redirect, CAPTCHA, password, OTP and login are `blocked` results with a released browser, never HTTP errors.

### Mutation checks (agent run, throwaway edits restored afterwards)

- Skipping the structure comparison fails the changed-label test. Removing the explicit `provider.verify` in the gate fails nothing (the accessor verifies too).

### Open items for the user

- Supervised live Greenhouse run (headed, synthetic data first, no submission): when, and on which page.
- Whether to add a user-reviewed correction flow for fields with pre-existing values.
- Whether to let the mapper propose checkbox values (needs an explicit rule), and whether to add first/last name to the profile schema (carried over).
- Numbering and scope of the next milestone (application tracking is the original next item).

## Milestone 9 controlled application submission - 2026-11-10 (authorized by the user; awaiting acceptance)

- **Decision (user, 2026-11-10):** Milestone 8 accepted. The rule "the user always performs the final submit" is amended: Playwright may click the native submit control once, only after the user explicitly authorizes that exact application in the local UI. Everything else in the invariants stands. Earlier documents keep their original wording as history.
- **Design decisions:** a separate package (`app/application_submission/`) so the Milestone 8 static "never clicks" tests stay intact; the only click in the codebase is in `submit_executor.py`. Milestone 8 hands over an in-memory `ExecutionHandoff` only for a `completed` fill.
- **Unresolved required fields are attested, not read.** Discovery never reads values, so every visible required field JobCopilot did not fill needs a per-field attestation; non-restricted fields also get a presence-only check; restricted and credential-like fields are never read.
- **Binding:** the confirmation carries a SHA-256 digest over submission, execution and review ids, approval-token digest, application key, company, title, page fingerprint, unresolved keys, submit-control name and form, verified count and form-action host; it is recomputed from a fresh inspection at click time.
- **Duplicate protection is in SQLite,** not only in memory: a partial UNIQUE index and one atomic claim UPDATE committed before the click; a `submitting` row found at start becomes `submission_unknown`.
- **Verified (fixtures):** a form POST that returns the form again, a page with confirmation words but the form still visible, a redirect off Greenhouse, an aborted request and a 500 all give `submission_unknown`, with exactly one POST and no retry.
- **Verified:** removing the click-time digest comparison was initially undetected by the tests (the structure checks caught every earlier case); a dedicated test now covers it.
- **Not verified:** Greenhouse's real confirmation page or submit control. No live page was contacted and no real application was submitted.
- **Deviation:** a blocked submission keeps the browser window open for the user's handoff (see the SOP).
- **Review correction (2026-11-10):** database initialization and restart recovery for the submission store moved from import time into an explicit FastAPI lifespan (`SubmissionRepository.initialize()`); the constructor has no side effects. Verified from an empty directory.
- **Live (non-submitting) result, 2026-11-10:** on the public Guidepoint page the Milestone 9 inspection identified the page, found exactly one native "Submit application" control inside the form posting to the same Greenhouse host, verified 3 filled fields, listed 14 unresolved required fields (7 comboboxes, 1 file input, free-text questions, one consent checkbox, one restricted question), and kept the browser open for handoff. Real Greenhouse forms are therefore mostly unresolved after an automatic fill; every one of those needs the user's own completion and attestation. The click and the real confirmation page remain unobserved.
- **2026-11-11:** the user accepted Milestone 9. Milestone 10 is not authorized.

## Milestone 10 application tracking - 2026-11-11 (authorized by the user; ACCEPTED by the user 2026-11-11)

- **2026-11-11 acceptance:** the user accepted Milestone 10 (460 passed, 1 known warning; UI verification 16/16; limitations as documented below and in the SOP). Milestones 1-10 are accepted. Milestone 11 — Reliability and V1 Acceptance is NOT AUTHORIZED and NOT STARTED. The open items below remain open for the user; none was decided by this acceptance.

### Numbering decision (user authorization)

- Milestone 10 = Application Tracking (the original "Milestone 8 — Application tracking" item). Milestone 11 = Reliability and V1 Acceptance (the original "Milestone 9" item), NOT authorized. Recorded in `BLAST.md` §14; historical headings are kept.

### Verified discoveries

- **Before this milestone only two things were persisted:** `jobs` (no link to any run) and `application_submissions` (outcome rows). Review and execution were in memory; blocked, failed, cancelled and completed fills vanished on restart. The real `data/jobcopilot.sqlite3` had 0 rows in every table.
- **The Milestone 9 row is the technical submission source of truth.** Tracking stores only its id and reads it at view time (`SubmissionRepository.list_all()` / `get`), so no second copy of the technical state exists. Milestone 9 recovery and reconciliation are untouched; tracking recovery only marks in-flight runs `interrupted`.
- **The reviewed page title is available at execution start** (`VerifiedApproval.report.page_title`), so company and job title can be recorded deterministically with the existing `job_identity` pattern before the browser opens; no new extraction was added.
- **The Milestone 8 static test forbids a call named `type`** (a Playwright action). The tracking package reuses the same static rule set, which caught `type(error).__name__` in the service; it now uses `error.__class__.__name__`.
- **Playwright's `inner_text` applies CSS `text-transform`,** so a driver that compares badge text must lower-case it (the Milestone 7 UI check hit the same thing).
- **Seeding two submissions for the same application in a throwaway launcher tripped the Milestone 9 one-locked-row rule** (`DuplicateSubmissionError`), confirming the safeguard is active in the real app; the seed was changed, not the rule.
- **Running the Milestone 9 lifespan test created the tracking tables in the real `data/jobcopilot.sqlite3`** (empty) before the test was isolated; the lifespan would create them at the next real start anyway. The test now points the tracking repository at a temporary file too.

### Decisions made within the authorization

- One run per Milestone 8 execution; runs of the same application are linked by `previous_run_id` (BLAST.md §8.3).
- Hooks are notification only and never raise into the fill or the submission; failures are kept as `last_error` and shown in a banner on the history page rather than hidden. Rationale: an audit-trail write failure must not abort a supervised fill or influence a submission decision.
- `filled` and `partially_filled` are resting states that survive a restart as last known states; only in-flight states become `interrupted`.
- No backfill from `application_submissions` or `jobs`: untracked Milestone 9 rows are listed as stored on the history page.
- Job linking is evidence-based: only when exactly one job record has the same host and path.
- The history page uses a wider main column and horizontally scrollable tables (plain CSS) so the eight columns fit at 1280px and do not overflow the page at 390px.

### Open items for the user

- Whether a user report should be allowed to be deleted (today it can be cleared to `not_reported`; the event log keeps every report).
- Whether a `filled` run whose browser was released should be closed explicitly (a possible Milestone 11 reliability item). *2026-11-12: a `filled` run whose window the user closes is now shown with no browser open; it keeps its results and a new execution starts a new run. Not closed automatically (no new behaviour).*
- Whether the history should offer filters (by state or company); not required by the four deliverables.

## Milestone 11 reliability and V1 acceptance - 2026-11-12 (authorized by the user 2026-11-11; implemented; ACCEPTED by the user 2026-11-12)

- **2026-11-12 acceptance:** the user formally accepted Milestone 11 and JobCopilot V1 (full regression 478 passed, 1 known Starlette TestClient deprecation warning; `compileall -q app` exit 0; supervised end-to-end validation 18/18 steps with synthetic data and no actual Submit click). **Milestones 1–11 are formally accepted; V1 is accepted.** Every verified discovery, sensitive-data observation and limitation below is retained; none was resolved or waived by the acceptance, and the open items below remain open for the user. No real employer application has been submitted. No code, tests, schema, dependencies or runtime behavior changed for this record.

### Verified discoveries

- **A closed browser window was reported as open.** Milestone 8's `browser_open` only checked that the worker thread was alive. Probe (synthetic pages, Chromium asked to close itself through CDP, as a user's close button does): before confirmation the next confirm ended `failed`/`browser_error` with 0 fields; after a completed fill the Milestone 9 preparation ended `blocked`/`live_inspection_failed`; during the final review the confirmation ended `blocked`/`live_inspection_failed` with 0 POSTs. So no false success existed, but every view said `browser_open: true` and the blocked page told the user to "check the page again". Corrected (see `architecture/application-execution.md`).
- **Playwright does not deliver the close event of an externally closed window until the next round trip**, so `page.is_closed()` alone can be stale; the probe therefore also makes a read-only `page.title()` call, which raises when the target is gone.
- **A probe must never wait behind a running browser step**: a worker-queue probe issued while a fill runs would block the request thread under the service lock while the browser thread needs that lock for its next transition. `BrowserWorker.probe` returns `None` when any call is queued or running, and a probe timeout counts as "in use".
- **A persisted `submission_unknown` could never be reconciled after a restart.** Startup recovery correctly produced the row, but the Milestone 9 service only knew in-memory operations: `GET /submissions/{id}` gave 404, `reconcile` was unreachable, and the partial UNIQUE index locked that application for ever (`DuplicateSubmissionError` on every new attempt). Corrected by restoring terminal rows read-only (see `architecture/application-submission.md`); the history now links to the submission screen.
- **A store failure after a confirmed click** leaves the row `submitting`; the in-memory view says `submitted` for that process only, the application stays locked, and the next start turns the row into `submission_unknown` for the user to reconcile. Fail closed; documented, not changed.
- **A hard termination of the process takes Chromium down**: with a child process holding an open browser through the real `BrowserWorker`, `TerminateProcess` (no `atexit`) left 0 Playwright processes (4 during). Playwright's driver exits when its pipe closes.
- **Headless Chromium runs as `chrome-headless-shell.exe`** under `ms-playwright` with Playwright 1.64; a process filter on `chrome` alone misses it (the first version of the kill check counted zero and was corrected).
- **Live `POST /jobs` on a real Greenhouse page** (first time, 2026-11-12): 201, `extraction_status: partial`, title extracted, company/location/employment type/experience/skills/responsibilities reported as `not_found` because the page lacks the semantic markup the deterministic parser looks for. Best-effort as documented; nothing inferred.
- **Live journey figures (secondary page, synthetic profile):** discovery 48 controls (13 supported, 11 unsupported, 24 informational, 0 restricted at discovery; warnings `captcha_present_invisible`, `iframes_not_inspected`); mapping 3 matched, 4 manual, 6 unmapped, 1 restricted ("Do you have the right to work in India?"), 10 unsupported, 14 required unresolved; approval 3 fields; fill 3/3 `filled_verified`; final review: company Guidepoint, one native "Submit application" control, 3 verified, 14 unresolved required fields (names, Resume/CV, five comboboxes of which one restricted, free-text questions, a lone "Yes" checkbox); all three confirmation refusals 409; the persisted row stayed `awaiting_final_confirmation` with no attempt time; cancel released the window; the run ended `submission_cancelled` with technical `cancelled`, linked to the job record; the user report was stored without touching the technical state. **Nothing was submitted and no click was attempted.**

### Sensitive-data review (M11.4) - findings, no defects

- `app/` contains no `logging` use and writes no files, screenshots or evidence; the only `print` calls are the discovery CLI's own stdout/stderr.
- The real `data/jobcopilot.sqlite3` has 0 rows in every table; the schemas hold identifiers, states, reasons, timestamps, company/title, URLs without query, and the user's note - no values, HTML, cookies or paths.
- Error messages: pydantic validation text (which echoes values) is withheld by the mapping and review services; profile-not-found messages name only the configured relative path; tracking `last_error` carries the exception class and SQLite message (constraint names, no values).
- Pages: the execution, submission and tracking pages carry no candidate values (asserted by tests and by the live journey); the review screen shows proposed values by design so the user can compare them.
- `.gitignore` covers `candidate_data/profile.yaml`, `candidate_data/resumes/`, `data/`, `.tmp/`, `logs/`, `.env`, `browser-profile/`, caches.
- `.tmp/` (ignored) holds regression logs, the Milestone 9/11 drivers, four screenshots from the Milestone 9 UI verification and the live-check outputs; all contain synthetic data only (the markers found are parametrized test ids). Kept as session evidence; the retention policy's 30-day window applies to them if the user wants it enforced by hand.
- `%TEMP%` holds Playwright profile folders dated August–October 2026, before this project existed; they are not JobCopilot's. The project's own sessions use temporary contexts that Playwright removes on close and on a hard kill.
- Four stray `python` processes started on 2026-11-10/11 (earlier UI-check launchers) were still running on the machine; not touched, reported to the user.

### Decisions made within the authorization

- Corrections were kept to the smallest change: no new states in Milestone 8 (only the reason code `browser_closed`), no change to the Milestone 9 click, claim, evidence or lock, one new transition pair in Milestone 10 (`interrupted → submitted | not_submitted`, reachable only through reconciliation) and a computed `terminal` flag so an interrupted run with nothing pending is still shown as final.
- Worker timeouts stay hard-coded (120 s / 300 s); tests cap them by patching `BrowserWorker.call`. A timeout now also sets the cancel flag so the overrunning step stops at its next check.
- The live journey used `TestClient` with the lifespan over the real routes and templates (same code path as uvicorn) with every singleton bound to a temporary folder; the submit click was replaced by a function that raises; a complete, valid confirmation was never sent.

### Open items for the user

- Whether the Milestone 3 parser should learn Greenhouse's page structure (company and location are in the page but not in the markup it reads); out of V1 scope.
- Whether the `.tmp/` evidence files should be deleted now or kept for the acceptance review.
- Whether to stop the four stray `python` processes from earlier sessions.

- 2026-11-17 (user decision): the profile schema now has optional `personal_information.first_name` / `last_name`, and First/Last Name labels (plus Given Name, Legal First Name, Family Name, Surname, Legal Last Name) map to them. They are never derived from `full_name`; Preferred First Name / Preferred Name remain schema-gap manual fields. Resolves the earlier open question about adding first/last name to the schema.

- 2026-11-17 (verified in code and tests; live cause inferred, not observed): a supervised live run on a Greenhouse job-boards application was blocked three times at final inspection with only `fields_removed` (no `fields_added`, no `approved_field_missing`). Greenhouse removes the `<input type=file>` after a file is attached and shows a chip with a "Remove" button, which discovery classes as informational, so a correct manual upload looked like a removed field and Milestone 9 could never pass after the user attached a resume. User decision: tolerate, in the Milestone 9 final inspection only, the disappearance of a reviewed file field that JobCopilot did not upload to and that is neither sensitive nor restricted; each one must be attested (reason `file_attached_by_you`, required or not). Everything else stays strict. A resume uploaded by JobCopilot whose input the portal then replaces still blocks (open limitation). Block messages now name the labels and control types of removed/added fields (no values).

## 2026-11-22 - Restricted-question list switched off (user decision)

The user decided that only a handful of categories should be restricted and asked to switch the list off until they rewrite and reactivate it. Implemented as `RESTRICTED_QUESTIONS_ENABLED = False` in `app/field_mapping/safety_rules.py`; every consumer (mapper, approval gate, page verifier, final submission inspection, alias validation) goes through `classify_restricted`, so one switch covers all. Kept on regardless: the credential rule and discovery's `sensitive` password detection (BLAST invariants 8-9). Work authorization, sponsorship, citizenship and demographic questions are now filled only from a verified saved answer (or approved manual entry); nothing is inferred, and the profile's `work_authorization` / `requires_sponsorship` preferences are still never a mapping source. Some UI help texts still name the dormant categories; harmless while only credentials can be restricted.

## 2026-11-22 - Milestone 12 reconnaissance method (decision within the authorization)

- Reconnaissance output is **structure-only JSON** (Milestone 5 discovery report + `data-automation-id` / role / `aria-*` / required markers / label and heading text). Raw page HTML is never saved, because a signed-in Workday page carries the user's data in headers and prefilled state. Test fixtures will be **hand-written synthetic HTML** reproducing the recorded structure, reviewed by the user.
- Verified on a synthetic page (not Workday): the accepted Milestone 5 scan labels a `aria-haspopup` button from its `aria-label` / content, which on a dropdown can be the selected answer; and an `aria-labelledby` that references the button itself pulls in its caption. The recon tool redacts both (length only). This is relevant for Milestone 13 Workday discovery: dropdown labels must come from the referenced label element, never from the control's own text.
- No Workday DOM fact is verified yet.

## 2026-11-22 - M12.1 first live Mavenir observation (partial)

- On the user-supplied posting `R0016290-1`, the first user-triggered read-only snapshot captured a "Start Your Application" dialog over the posting. Visible choices: "Autofill with Resume" (`data-automation-id="autofillWithResume"`), "Apply Manually" (`applyManually`), and "Use My Last Application" (`useMyLastApplication`), all anchors with `role="button"`. The posting's Apply link uses `adventureButton`.
- The scanned top-level page had 71 structural elements, no form, password input, file input, or open shadow root. One visible iframe was identified by host/title only: `applywithlinkedin.myworkdaygadgets.com` / `applyWithLinkedIn`; its contents were not inspected. Milestone 5 reported `failed` with `no_form_controls` and `iframes_not_inspected`, consistent with this chooser rather than an application form.
- Evidence: `.tmp/workday_recon/mavenir-20261122-210143/01-first-application-page.json` (the filename reflects the requested scan, not a verified application wizard page). No control values or browser session state were saved. Sign-in completion and wizard markup remain unverified. The user was asked to continue manually; JobCopilot has not clicked or filled anything.

## 2026-11-22 - M12.1 Mavenir application page reached

- After the user confirmed application fields were visible, `02-my-information.json` captured My Information, step 1 of 5. The progress labels also show My Experience, Application Questions, Voluntary Disclosures, and Review. Only My Information was scanned; later pages remain unverified. The query-stripped URL path stayed the same as the posting/chooser, so URL alone does not distinguish these observed states.
- The structural scan found 149 elements, zero forms/password inputs/file inputs/open shadow roots/iframes. Existing Milestone 5 discovery is `partial`: 14 supported, 4 ambiguous, 1 unsupported, 12 informational, zero restricted; page issue `no_form_element`. These are existing scanner classifications, not verified Workday fill support.
- **Privacy correction:** the structural scanner's `promptAriaInstruction` text contained a selected dropdown answer. The previously broad instruction/error text capture was unsafe. Removed that text from the saved JSON; updated `.tmp/workday_recon.py` to omit instruction/error text and remove such descendants from copied label/heading text. The local synthetic check passed for 8 planted values while retaining a field label, heading, and navigation caption. This supersedes the earlier assumption that all selected answer text was excluded. The running interactive process still holds the older script in memory: no more snapshots should be requested from it.
- M12.1 is complete for one employer site based on the user's manual continuation and the observed application page. No credential entry or login gate was observed or captured. Browser remains open for the user; no automated field entry, click, upload, or navigation after the initial URL. M12.2 fixtures and M12.3 SOP remain unstarted.

## 2026-11-23 - M12.2 evidence record and initial synthetic fixtures (in progress)

**Superseding status:** M12.2 accepted by the user on 2026-11-23, preserving all
evidence gaps below. M12.3 (`architecture/workday.md`) and Milestone 12 overall
were also accepted by the user on 2026-11-23. M13-M17 remain unauthorized and
unstarted. Earlier pending-page and acceptance statements below are historical.
No new live observation or application behavior is introduced by the SOP.

- M12.3 consolidates accepted structure evidence into a supervised procedure and explicit unsupported list. It distinguishes M5 classifications from Workday support, visual required markers from native validation, selected-item lists from available options, user-reported Review labels from observed DOM, and current dormant question categories from the always-active credential restrictions. No new mapping rules or data contract were needed.
- Documentation validation passed: five local links resolve, code fences balanced, M12.2/M12.3 implementation checkboxes checked with acceptance states explicit, M13 pending, five fixtures present, twelve SOP markers match the fixtures, and no invented Review fixture. No live browser action or runtime regression was performed for this documentation-only task.

- Latest supervised observations: Application Questions (`applyFlowPrimaryQuestionsPage`, 137 elements, M5 partial 3 supported/11 ambiguous/20 informational) and Voluntary Disclosures (`applyFlowVoluntaryDisclosuresPage`, 94 elements, M5 partial 4 supported/2 ambiguous/13 informational). Both zero forms/password/file inputs/iframes/open shadow roots. Questions URL now locale-prefixed with `/apply/applyManually`; Disclosures shares it, so URL cannot distinguish these two steps. Questions has nine opaque-id dropdown buttons with hidden text helpers, availability month/day/year spinbuttons, optional current-salary textarea and required salary-expectations text. Disclosures has gender/nationality dropdown buttons, required birth-date segments and required terms checkbox. Labels and required evidence recorded in fixture README; no answers copied into fixtures.
- User confirmed Review readiness, no submission, and Back / Submit labels. DOM/automation ids unverified: computer-use inventory found the correct Workday window but attach failed twice after refresh (`window id 329180 no longer belongs to Chrome; current owner is Chrome`). No generic recon snapshot over the personal Review summary and no guessed Review fixture. Browser left open; do not request a generic Review snapshot. Five fixtures and evidence README prepared for user review; M12.2 remains unchecked with explicit evidence gaps, M12.3 unstarted.

- Later capture after user confirmed readiness: My Experience, same posting URL, `applyFlowMyExpPage`, 203 elements, 1 hidden file input, zero forms/passwords/iframes/open shadow roots. M5 partial: 10 supported / 14 ambiguous / 0 unsupported / 24 informational, no_form_element. Work dates use month/year spinbutton inputs and calendar-icon role buttons; education dates use year-only segments. Visible upload picker `select-files` has hidden `file-upload-input-ref`; no accept/required/aria-required recorded, no upload performed. Four add-button markers observed; no repeatable interaction. Facts and limitations recorded in fixture README; blank representative fixture passed local checks. Application Questions and later pages still pending.

- Re-read the two M12.1 JSON captures; recorded verified markup, labels, required evidence, page coverage and gaps in `tests/fixtures/workday/README.md`. Country and Phone Device Type are buttons with `aria-haspopup=listbox`, not native selects; their starred labels have no native required or aria-required attribute in the capture. Country Phone Code is a text-like search input nested in a custom multiselect with a selected-item list; this list does not establish available choices, and M5 text classification does not establish safe fill support.
- Hand-written chooser and My Information fixtures contain structural subsets only. Wrapper/label scaffolding is simplified, generated ids replaced/omitted, selected captions/options empty, and external iframe/site chrome omitted. No raw live HTML or candidate values copied. Counts intentionally differ from live evidence. Local structural checks passed for both; no live control interaction was verified.
- User chose to capture remaining pages together. The corrected scanner's synthetic privacy check passed again (8 planted values absent). Sandboxed external navigation failed with `ERR_NETWORK_ACCESS_DENIED`; a network-enabled fresh process successfully opened Mavenir and reached its terminal snapshot prompt. No snapshot in that process yet; user asked to navigate manually to My Experience. M12.2 incomplete; M12.3 unstarted.
## 2026-11-29 — M16 interim findings

- Workday history uses separate local run and page-event tables; the manual
  submission report is distinct from technical evidence. Records include fixed
  page markers and counts, not candidate answers or filenames.
- Supervised Mavenir: four page reviews were recorded in one run after manual
  navigation. Seven approved My Information values were already populated and
  preserved; the fill result was partial with zero verified writes. Salary
  proposals were left unapproved; no upload or submission occurred.
- Server restart marked the prior active run interrupted. Native Windows helper
  window binding failed twice with an owner mismatch, so the user navigated.
  Live Review, successful new writes and manual submission reporting are not
  established. Full regression remains deferred.

## 2026-11-29 — M16 closure verification correction

User confirmed M16 completion with documented limits retained. The full suite
reported 651 passed and one architecture-guard failure: SQLite import outside
`repository.py`. Workday persistence was relocated into that module, with no
guard relaxation. Post-fix affected checks passed (12 and 51 tests); compilation
passed. No second full-suite run was performed, so the original run must not be
reported as fully passing. Live successful new writes, Review and manual report
verification remain absent; M17 is not authorized.

