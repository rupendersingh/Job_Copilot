# JobCopilot V1

JobCopilot is a local-first assistant that prepares **one Greenhouse application at a time** from a candidate profile
you maintain yourself. It discovers the form, proposes mappings from your verified facts, lets you review and approve
them, fills only the approved fields, reads every value back from the live page, and records the run locally. Since
Milestone 9 it can also perform **one native submit click**, but only after you confirm that exact application on the
final-review screen; it never submits on its own, never retries, and never bypasses an access control.

Everything runs on your computer: FastAPI + Jinja2 plain HTML forms, Playwright/Chromium, Pydantic, SQLite, a YAML
profile. There is no cloud component, no account, and no LLM in V1.

**Workday read-only discovery (Milestone 13).** Start the app as below, then open
`http://127.0.0.1:8000/discovery-browser` (also linked from application history).
Enter an HTTPS Workday posting URL and choose **Open discovery browser**. Sign
in and navigate to the application fields manually in that window. Use **Review
current Workday page** to scan and map in one step; standalone **Scan current page**
is optional diagnostics. Scanning does not navigate, fill or submit. Move between
pages yourself and start a fresh review. Password/OTP/login/visible CAPTCHA pages remain
blocked. Custom dropdowns, dates, search widgets and uploads remain unsupported;
Approved text filling is now partially implemented in M15, as described below.
**Close discovery browser** discards
sign-in state; an app restart also requires signing in again. Reports stay in
memory and are returned without storage. See [Workday SOP](architecture/workday.md)
for evidence limits; Review-summary capture is not verified.

**Workday per-page review (Milestone 14).** With My Information, Application
Questions or the captured Voluntary Disclosures step open, choose **Review current
Workday page**. This scans again and opens the existing mapping review screen.
Approve, reject, correct or hand off each eligible proposal, then complete the
review to obtain a signed approval for that page. Review alone fills nothing. Move between
pages yourself and start a new review for each page. A new scan/review, a changed
page or a closed browser invalidates the earlier page approval. My Experience,
Self-Identify, unknown steps and Review summaries remain manual. Optional
`location.address_line1`, `address_line2`, `address_line3` and `postal_code` map
the corresponding observed text fields when supplied. Missing values, local names
and phone extension remain manual. Credentials remain blocked; the question-category switch
is still dormant under the user's current rules. No Workday submission is automated.

**Workday approved text filling (Milestone 15, in progress).** After completing
the page review, check the approved values, tick the fill confirmation and choose
**Fill approved fields on this page**. This uses the same browser and fills only
approved supported text fields. Existing values stay untouched; the page is
checked before writes and values are read back immediately and in a final pass.
Each review permits one attempt. Inspect the results and any manual fields before
continuing yourself. A verified fill is not confirmation that the whole application
is complete. No Next, Save, Add or Submit action is automated on Workday.

Dropdown/date handling and separately confirmed resume upload are still pending.
M15.2 static checks are implemented; M15 overall is not complete or accepted.
Verification so far is synthetic for filling, with live structural dropdown
observations only. No live automated Workday fill/upload has been verified.
If an already-running server predates these changes, it must be restarted to
load them; that discards its temporary sign-in. Separate verification windows
are not the app's discovery browser. See [Workday SOP](architecture/workday.md).

The authorized 2026-11-26 profile enrichment preserves existing local facts and
answers and leaves the supplied legacy file unchanged. Human-written/picked answers
retain user-supplied verified provenance; unknown authorship and AI drafts stay
unverified. Current salary retains only the supplied amount/currency, with no
assumed pay period. Expected salary uses the existing profile preference. A saved
relocation answer does not make Workday's custom dropdown supported. Every proposed
field still needs approval. Restart the app to load updated Python models/mappings;
closing the temporary Workday browser discards its sign-in state.

## 1. Setup

Requirements: Windows (verified) or another OS with Python **3.11** and the Chromium build that Playwright installs.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Start the local application and check its health:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
# http://127.0.0.1:8000/health  ->  {"status":"ok"}
```

**Local database.** `data/jobcopilot.sqlite3` is created automatically. The `jobs` table appears when the application
module is imported; the `application_submissions`, `application_runs` and `application_run_events` tables are created
by the application's startup (FastAPI lifespan), which also runs restart recovery (see Recovery). No manual migration
exists or is needed; delete the file to start from an empty history.

**Candidate profile.** Copy the placeholder and fill in only facts that are true for you:

```powershell
Copy-Item candidate_data\profile.example.yaml candidate_data\profile.yaml
```

`candidate_data/profile.yaml` is ignored by version control. Its sections are `personal_information` (full name,
email, phone), `location`, `professional_summary`, `employment_history`, `education`, `skills`, `certifications`,
`online_profiles` (label + URL; use the labels `LinkedIn`, `GitHub`, `Portfolio` or `Website` so they can be mapped),
`resume_references`, `reusable_answers` and `application_preferences`. Unknown keys are rejected, so passwords and
similar can never be stored by accident. A `reusable_answer` is used only when it is `verified` and not `ai_generated`.
`work_authorization` and `requires_sponsorship` may be recorded for your own reference but are **never** used to fill a
form.

**Resume directory.** Put resume files under `candidate_data/resumes/` (ignored by version control) and reference one
in the profile with a relative path, for example:

```yaml
resume_references:
  - label: Main resume
    path: candidate_data/resumes/main.pdf
```

Only `.pdf`, `.doc`, `.docx`, `.rtf` and `.txt` files of at most 10 MB inside that folder can be uploaded, only when the
form's file field accepts the type, and only after a separate confirmation on the filling screen.

Run the automated tests (about 6–8 minutes; every browser test uses synthetic local pages, never the network):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 2. Normal operation

All screens live under `http://127.0.0.1:8000`. Each step needs your explicit action; nothing runs in the background.

1. **Job URL intake** – `POST /jobs` with `{"source_url": "<job page URL>"}` reads the public page once and stores the
   extracted job facts (title, company, location, requirements, status and extraction issues; never the raw HTML).
   `GET /jobs/{job_id}` returns the record. Fields that cannot be extracted stay `null` and are listed as issues.
2. **Form discovery** (read-only, nothing stored) – `POST /form-discoveries` with `{"application_url": "<greenhouse
   application URL>"}`, or supervised from the command line:
   `.\.venv\Scripts\python.exe -m app.form_discovery "<greenhouse URL>" --headed`.
   The report lists every control with its label, type, required state and status (`supported`, `ambiguous`,
   `unsupported`, `informational`, `restricted`) and page issues such as an invisible reCAPTCHA. A visible CAPTCHA,
   password or one-time-code field, login page or redirect gives `blocked` with no fields.
3. **Mapping review** – open `/reviews/new`, paste the discovery report, and decide every proposed mapping:
   approve, reject, correct (for this application only; the profile is never changed), or hand off for manual entry.
   Restricted fields (credentials, work authorization, sponsorship, citizenship, demographics, disability, veteran,
   EEO) and unsupported controls (comboboxes, date-year inputs, custom widgets) accept no decision and stay yours to
   answer in the form. Completing the review issues a signed approval that is valid for 60 minutes, only in this
   process, and only while the profile and mapping rules are unchanged.
4. **Application filling** – open `/executions/new`, enter the review id (or paste the approval). JobCopilot reopens the
   reviewed URL in a visible Chromium window, re-checks the page (gates, identity, structure), and shows a preview
   with **no values**. Nothing is typed until you tick *Fill approved fields*; a resume upload needs its own tick.
   Each field is read back; the first failure stops the run. The window stays open for you to complete the manual
   fields.
5. **Controlled submission review** – from a completed fill, *Prepare the final submission review* re-inspects the
   live page and shows exactly what would be submitted: company, role, destination host, the single native submit
   control found, how many approved fields were read back again, and every required field you must complete yourself.
   Submission happens only when you tick the three acknowledgements, attest every listed manual field, and press
   *Submit application to {Company}*. JobCopilot then clicks once, waits for positive portal evidence, and records
   `submitted` or `submission_unknown`. It never clicks twice.
6. **Application history** – `/applications` lists every recorded run with its workflow state and the technical
   submission outcome; `/applications/{run_id}` shows the timeline and references.
7. **User-reported outcome** – on the run's detail page record *I submitted* / *I did not submit* with an optional note.
   Your report is stored separately from the technical state and never changes it.

## 3. Recovery

For current-page discovery, `ERR_NETWORK_ACCESS_DENIED` means Chromium started
but its execution environment denied posting navigation. Stop that local server
and start it from a terminal/environment with network permission using the setup
command above. No browser security changes are needed. Failed opening closes its
temporary window; manually choose **Open discovery browser** again after resolving
access. A distinct error is shown when Chromium itself cannot start.

| Situation | What JobCopilot does | What you do |
|---|---|---|
| **Browser window closed by you** (before filling, after a fill, or during the final review) | Detects the closed window on the next request: a pending fill becomes `failed` (`browser_closed`), a completed fill keeps its results but reports no window, a pending final review becomes `failed_before_submission` (`page_not_open`). Nothing is clicked. | Start a new execution from a valid review (or a new review). |
| **Application process terminated** (crash, Ctrl+C, machine restart) | Chromium exits with the process (verified with a hard kill). At the next start, in-flight runs become `interrupted`; an unclaimed final review becomes `cancelled`; a claimed attempt whose outcome was not recorded becomes `submission_unknown`. All reviews and approvals are gone (per-process signing key). | Open `/applications` to see what was interrupted; start again from discovery. |
| **Interrupted application execution** (timeout, navigation failure, network failure) | The run ends `failed` with `browser_error`; the browser is released; nothing is retried. | Check the page yourself; start a new execution. |
| **Interrupted submission / `submission_unknown`** | The application is locked against any further attempt. The row survives restarts and `/submissions/{id}` can show it even after a restart (linked from the history page). | Check the employer portal or your confirmation e-mail, then record *It was submitted* or *It was not submitted* on that screen. Only *not submitted* frees the application for a new full fill, review and confirmation. |
| **Database initialization or access failure** | Startup fails loudly if `data/` is not writable. A tracking write that fails during a run never stops the fill or the submission; it is shown as a red banner on `/applications`. A submission outcome that cannot be written leaves the row `submitting`, which becomes `submission_unknown` at the next start (never a retry). | Fix the folder permissions or disk, restart, then reconcile any unknown outcome as above. |
| **Tracking failure** | See the banner on `/applications`; the Milestone 9 outcome rows remain the technical source of truth and untracked rows are listed separately. | Nothing is lost that decides an outcome; start the next run normally. |
| **Invalid or expired review approval** | Filling and submission refuse it (`expired`, `invalidated`, `token_invalid`, `not_complete`) and release the browser. Any profile edit or rule change invalidates outstanding approvals. | Run a new review. |
| **Blocked application form** (visible CAPTCHA, login, password, one-time code, redirect, structural change, unsupported submit control) | Stops with a reason code. During the final review the window stays open so you can handle the gate yourself; *Check the page again* re-inspects from scratch. JobCopilot never solves or bypasses a gate. | Handle it in the window, then re-check or complete the application yourself. |

## 4. Known limitations (V1)

- **Greenhouse only**, public application pages on `greenhouse.io` hosts. Other ATS platforms are not supported.
- **Single-page forms only.** Multi-page application wizards are not supported: a page whose button is "Next" is filled
  as far as its supported fields go, and the final review stops with `submit_control_name_unrecognized`.
- **Unsupported controls stay manual:** comboboxes (most Greenhouse dropdowns, including Country and screening
  questions), date-year inputs, custom ARIA or contenteditable widgets, controls inside iframes (only the main frame
  is inspected; a warning is shown). Their options are never discovered.
- **Restricted questions are never answered**, mapped or filled, whatever the profile contains.
- **No CAPTCHA or OTP handling, no login, no account creation.** A visible challenge blocks; an invisible reCAPTCHA is
  a warning and may still challenge at submission, in which case the outcome is `submission_unknown` for you to
  reconcile.
- **No autonomous or bulk applications**: one run at a time, every step user-triggered.
- **Submission evidence is limited** to a small vocabulary (three confirmation texts, one URL pattern). An
  unrecognised confirmation is `submission_unknown`, never a false `submitted`. The real Greenhouse confirmation page
  has not been observed, because no real application has been submitted during development.
- **Field mapping is exact-label only** (no fuzzy or semantic matching); first/last name fields are filled only from
  `personal_information.first_name` / `last_name` (never split from the full name; preferred-name fields stay manual); a value already present in a field is never overwritten.
- **Review state is in memory**: 60-minute expiry, one live review, lost on restart.
- **Job extraction is best-effort**: on the live test page only the title was extracted; the other fields are listed
  as extraction issues.
- **Nothing is deleted automatically.** The app writes no logs, screenshots or temporary files, so the approved
  30-day/7-day retention windows have nothing to act on; history is kept until you delete the database.

## 5. Data handling

Private files stay local and out of version control: `candidate_data/profile.yaml`, `candidate_data/resumes/`,
`data/`, `.tmp/`, `logs/`, `.env`. Browser contexts are temporary and non-persistent; cookies, sessions, passwords and
one-time codes are never stored. The database holds job facts, run states, reason codes, timestamps, company and job
title, URLs without query strings, and your own notes; never form values, candidate data or page HTML. Screens never
show candidate values except the review screen, where you compare them with the form.
