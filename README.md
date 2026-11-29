# JobCopilot

JobCopilot is a local application for preparing one Greenhouse or supported Workday application at a time from verified candidate facts. It uses Python 3.11, FastAPI, Jinja2 plain HTML forms, Playwright/Chromium, Pydantic, SQLite and YAML. No cloud service or LLM is used.

Greenhouse supports review, approved filling, read-back and a separately confirmed one-shot submission. Workday navigation and submission stay manual. See [current milestone status](task_plan.md#current-milestone-status) and [verification limits](architecture/workday.md#capabilities-and-evidence).

## Workday workflow

1. Start the app, open `http://127.0.0.1:8000/discovery-browser`, supply the posting URL and choose **Open discovery browser**. Sign in and handle security gates manually in that temporary window.
2. Navigate to My Information, Application Questions or the captured Voluntary Disclosures step; My Experience review is resume-only. Choose **Review current Workday page** to scan and map. Standalone **Scan current page** is diagnostic and invalidates an earlier approval.
3. Review each eligible proposal, approve/correct/reject or hand off, then complete the review. Missing facts and unsupported controls stay manual. Saved answers are proposals, not automatic approval.
4. Confirm **Fill approved fields on this page**. Each review permits one attempt, with no overwrite and immediate/final read-back. Resume upload additionally requires a filename preview bound to the exact file and a separate upload confirmation.
5. Inspect results and complete manual fields yourself. Navigate yourself and obtain a fresh review for each page. Do not retry a consumed review after uncertainty. Review summaries and Self-Identify remain outside verified review support.
6. View `/workday-applications` for session history and per-page event counts. Record your submission status manually on the run detail screen; this does not establish technical submission.

Implemented controls include supported text fields, the exact observed Phone Device Type widget, full month/day/year groups on non-repeatable question pages, and the scoped resume attachment. Other dropdowns/search widgets, partial dates and repeatable work/education/language fields remain manual. Phone selection was observed live; date writes and resume uploads remain fixture-verified only. Existing live date/attachment values were preserved. The evidence threshold for date/upload support is unresolved; this guide is not authorization for a new live write. See [open decision D1](findings.md#open-decisions-and-evidence-gaps).

Closing the browser or restarting the app discards sign-in and transient reviews. Active Workday tracking runs become interrupted on process startup; nothing resumes automatically. Password/OTP/login/visible CAPTCHA pages block automation. Credential restrictions remain active; other question-category restrictions are dormant and no answer may be inferred.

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

## 2. Greenhouse operation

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
   Restricted fields (credentials, plus any question categories explicitly enabled in the rules) and unsupported controls (comboboxes, date-year inputs, custom widgets) accept no decision and stay yours to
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

## 4. Greenhouse limitations

- **Greenhouse only**, public application pages on `greenhouse.io` hosts. Other ATS platforms are not supported.
- **Single-page forms only.** Multi-page application wizards are not supported: a page whose button is "Next" is filled
  as far as its supported fields go, and the final review stops with `submit_control_name_unrecognized`.
- **Unsupported controls stay manual:** comboboxes (most Greenhouse dropdowns, including Country and screening
  questions), date-year inputs, custom ARIA or contenteditable widgets, controls inside iframes (only the main frame
  is inspected; a warning is shown). Their options are never discovered.
- **Credentials are always restricted.** Other question-category restrictions are currently dormant; verified exact answers still require review and approval. Enabled restricted categories cannot be mapped or filled.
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
- **Nothing is deleted automatically.** Application history stays until explicitly deleted. Development/reconnaissance evidence in `.tmp/` still needs manual retention handling: evidence/logs/screenshots 30 days, successful temporary files after processing, failed-run temporary files after 7 days. The project owner or an explicitly authorized cleanup task performs deletion; no cleanup job is implemented.

## 5. Data handling

Private files stay local and out of version control: `candidate_data/profile.yaml`, `candidate_data/resumes/`,
`data/`, `.tmp/`, `logs/`, `.env`. Browser contexts are temporary and non-persistent; cookies, sessions, passwords and
one-time codes are never stored. The database holds job facts, run states, reason codes, timestamps, company and job
title, and your own notes. Tracking/submission URLs omit query strings; job records preserve the supplied source URL, including its query string. The database does not store form answers, credentials or raw page HTML. Review screens show candidate proposals for approval; upload previews show the approved filename. History and fill results omit candidate values.
