# Application Submission SOP (Milestone 9 — Controlled Application Submission)

## Authorization and scope amendment

On **2026-11-10** the user accepted Milestone 8 and explicitly authorized Milestone 9. This authorization **supersedes the
earlier V1 rule that the user must always click the final submit button themselves** (BLAST.md §5.6, §10 invariant 3,
`application-lifecycle.md`, and the "never submits" statements in the Milestone 1–8 documents). Those statements are kept as
historical record; the amendment is recorded in `BLAST.md` (§10 and the amendment note), `findings.md`, and `progress.md`.

The amendment is narrow. JobCopilot may perform **one native submit click for one Greenhouse application, after the user has
explicitly authorized that exact application on the local final-review screen.** It does **not** authorize bulk, concurrent,
scheduled or unattended applications, job search or selection, account creation, credential, password or OTP handling, CAPTCHA
solving or bypass, answers to legal/eligibility/protected-category questions, new ATS providers, LLMs, new frameworks, or any
Milestone 10 work.

Numbering note: milestones keep their accepted numbers. Milestone 9 is "Controlled Application Submission". The earlier
"application tracking" item that once followed filling is **not** built here; Milestone 9 persists only the submission outcome
(below). Application tracking, if wanted, needs its own authorization and would reuse the `application_submissions` table.

## Workflow

```text
completed Milestone 8 execution (state `completed`, browser still open)
  -> POST /submissions {execution_id}                      (prepare: inspect only, never clicks)
       1. execution is `completed`, handoff and browser present; application not already locked
       2. Milestone 7 approval re-verified (HMAC, review, expiry, profile + rules freshness; token unchanged)
       3. fresh read-only live discovery on the browser thread
       4. gates / host / identity / structure vs. the reviewed snapshot / fingerprint equal to the filled page
       5. every automatically filled field read back against its approved value; no restricted/unsupported field filled
       6. required fields JobCopilot did not fill listed as unresolved (each needs user attestation)
       7. job title and company identified; exactly one native submit control; form action host allowed
       8. final review screen + binding digest                       -> awaiting_final_confirmation
  -> POST /submissions/{id}/confirm   (the user's explicit act)
       three explicit flags + binding digest + attestation of every unresolved required field
       -> state `submitting` (in memory) -> on the browser thread: full re-inspection, digest must equal the preview's,
          presence check of attested fields, ATOMIC DATABASE CLAIM, ONE native click, positive-evidence check
  -> submitted | submission_unknown      (blocked | failed_before_submission when nothing was clicked)
```

Nothing in this chain is reachable by page load (GET never inspects or claims), redirect, startup, a background task, or the
end of Milestone 8. There is no scheduler, queue, retry, or startup hook. Static tests enforce it.

## Modules (`app/application_submission/`)

| Module | Responsibility |
|---|---|
| `models.py` | Contracts, `SubmissionState`, the explicit `TRANSITIONS` table, `LOCKING_STATES`. Views and the preview contain no candidate values, protected answers or file paths. |
| `inspection.py` | Fresh read-only inspection (browser thread), unresolved-required computation, attestation presence checks, the binding digest. |
| `submit_locator.py` | Finds the single native submit control (read-only). |
| `submit_executor.py` | **The only module that clicks.** One `.click(` call. |
| `outcome_verifier.py` | Positive-evidence check after the click (read-only polling). |
| `repository.py` | SQLite persistence and the atomic one-shot claim. Only SQL module. |
| `service.py` | `ApplicationSubmissionService`: state machine, orchestration, views. `confirmation_problem` is the explicit-authorization guard. |
| `routes.py` | JSON API and Jinja2 plain-form pages (`app/templates/application_submission/`). No HTMX. |

Changes to accepted code (minimal, justified): `ApplicationExecutionService` keeps an in-memory `ExecutionHandoff` (verified
approval, the verified operations, the live page, the fill fingerprint) after a **completed** fill, exposes `handoff()`,
`browser_open()`, `release_handoff()` and `set_submission_busy_probe()`, refuses to release or supersede an execution while a
submission is preparing or in flight, and its user-facing sentences no longer say "never submits". Milestone 8 filling
behaviour, the approval lifecycle and HMAC behaviour are unchanged. The handoff holds approved values in memory only and is
dropped on release, cancel, supersede, trim, shutdown and when the submission concludes.

## Routes

| Route | Purpose |
|---|---|
| `GET /submissions/new` | Page: enter a completed execution id. |
| `POST /submissions` | Prepare. Body `{"execution_id": ...}` or a form. 201 + view (JSON) or 303 (form). |
| `GET /submissions/{id}` | View (JSON) or page (`Accept: text/html`). Read-only: never inspects, claims or submits. |
| `POST /submissions/{id}/confirm` | The explicit confirmation: `confirm_reviewed`, `confirm_target_correct`, `confirm_submit`, `binding_digest`, `attested_manual_fields[]`. |
| `POST /submissions/{id}/cancel` | Before submission: cancel and release the browser. After: release the browser only. Refused while preparing/submitting. |
| `POST /submissions/{id}/reconcile` | The user's decision about a `submission_unknown` result (`submitted` or `not_submitted`, plus `confirm`). |

HTTP: 404 unknown id; 409 wrong state, duplicate, busy, missing confirmation or attestation, digest mismatch, or an application
that already has a submission; 422 malformed body; 403 cross-origin POST. Gate and page problems are **results** (state
`blocked`), not HTTP errors.

## States

| State | Meaning |
|---|---|
| `preparing` | Internal pre-state: the gates are being checked. |
| `ready_for_submission` | Every pre-submission gate passed; the review is being built. |
| `awaiting_final_confirmation` | The user is looking at the final review. Only state from which `submitting` can be entered. |
| `submitting` | The user confirmed. Re-check, claim, one click, evidence check. Cannot be cancelled. |
| `submitted` | A positive portal signal was observed (or the user reconciled it; evidence type says which). |
| `blocked` | A gate failed; nothing was clicked. The window stays open so the user can handle it (see deviations). |
| `failed_before_submission` | A technical fault before the click; nothing was clicked. Browser released. |
| `submission_unknown` | The click may have happened but success is not evidenced. **Never retried.** |
| `cancelled` | The user (or a newer review) cancelled before submission. |
| `not_submitted` | The user reconciled a `submission_unknown` as "not submitted". |

`TRANSITIONS` is enforced by `_transition` (illegal ones raise). `submitting` is reachable only from
`awaiting_final_confirmation`; `submission_unknown` leaves only by explicit user reconciliation.

## The pre-submission gates (all re-checked live, immediately before the click)

Nothing from Milestone 8 is trusted by itself. In order: approval verification; live gates (visible CAPTCHA, password, OTP,
login-like path, redirect); Greenhouse host; identity (host, path, title); structural comparison with the reviewed snapshot
(`compare_structure`: no field added, removed, changed or newly restricted, with the single manual-upload exception below; a
block names the labels and control types of the removed or added fields, never a value); fingerprint equal to the filled page's; per-field
read-back of every automatically filled value (`approved_value_changed`); defence-in-depth `ineligibility` re-check
(`restricted_or_unsupported_field_was_filled`); at least one verified field; company and title identified
(`job_identity_not_identified`); attested fields present; exactly one submit control; form action host allowed; submit control
in the same form as the filled fields. Any failure blocks and explains. Nothing is repaired or retried.

**Unresolved required fields.** Discovery never reads values, so every visible required field that was not filled and verified
by JobCopilot (manual, unmapped, pre-existing, unsupported, ambiguous, restricted) is listed. Each needs the user's attestation
("I completed this myself"). Attestation keys are stable structural digests (live field ids change per discovery). For
non-restricted fields with a stable locator, the server also checks **presence only** (non-empty) and blocks an attested but
empty field (`attested_field_empty`). Restricted and credential-like fields are never read, even for presence; the
attestation is the only evidence and the preview says so. Restricted questions are never answered, recommended or defaulted.

**Manual file attachments (added 2026-11-17, user-authorized).** Greenhouse removes the `<input type=file>` once the user
attaches a file and shows a filename chip with a "Remove" button (informational), so a correct manual upload looked like a
removed field and every preparation was blocked with `fields_removed`. The final inspection (Milestone 9 only) now tolerates
the disappearance of a reviewed **file** field when all of these hold: JobCopilot performed no upload to it (it is not the
target of a Milestone 8 operation), it is not sensitive, and it is not restricted. Each such field is listed as an unresolved
field with reason `file_attached_by_you`, **required or not**, and needs the user's attestation; it is attestation-only (the
file is never read). The fingerprint is computed over the live fields plus the tolerated removed fields, so it still equals the
filled page's only if nothing else changed. Any other removal, any addition or change, and the disappearance of a file
JobCopilot uploaded still block. Attaching or detaching a file after the preview changes the unresolved list and therefore the
binding digest (`page_changed_since_review`). Milestone 8's own comparisons are unchanged and tolerate nothing.

## Final review screen

Shows company, job title, application URL (no query), destination (host and path, plus form-action host when declared), the
submit control found, count of approved fields filled and read back again just now, resume status (filename), unresolved
required fields (with attestation checkboxes), outstanding items from the fill result, and warnings/limits. It never shows
candidate values, protected answers, credentials or paths. The distinct action is **"Submit application to {Company}"**, with
two acknowledgements (reviewed; company, role and application correct). A refresh, a GET, a previous approval or a
Milestone 8 confirmation cannot stand in for it.

**Binding.** `binding_digest` = SHA-256 over: submission id, execution id, review id, digest of the approval token, application
key, company, job title, page fingerprint, sorted unresolved keys, submit-control name and form index, verified-field count,
form action host. It is recomputed from a fresh live inspection at click time; any difference blocks
(`page_changed_since_review`). A digest from another review, job or page cannot authorize this one.

## One-shot submission

* **Control**: a visible control inside a `<form>` that the browser treats as submit (`button` without type or `type=submit`,
  `input type=submit|image`) with accessible name `submit application`, `submit my application` or `submit` (exact, case-folded).
  Exactly one visible such control on the whole page; disabled, hidden-only, several, renamed, or outside the filled form → stop.
* **Action**: `Locator.click()` exactly once, in `submit_executor.py`. Never Enter, never `submit()` / `requestSubmit`, never a
  script or direct HTTP request, never a guessed button, never a second click, never a retry.
* **Claim**: immediately before the click, `claim_attempt` runs one atomic `UPDATE ... state='submitting'` that requires the
  row to be `awaiting_final_confirmation`; a partial UNIQUE index allows at most one `submitting|submitted|submission_unknown`
  row per application key (host + path of the reviewed URL, query ignored). The claim is committed before the click. Combined
  with the in-memory state, a double click, repeated callback, concurrent request, second process or restart cannot click twice.
  A caller that times out marks the operation abandoned under the same lock used for the claim, so a late browser step cannot
  claim or click.
* **Evidence** (`find_evidence`, read-only polling until `outcome_timeout_s`): success needs ALL of — the page is still on an
  allowed Greenhouse host, **no** native submit control is visible any more, and a recognised confirmation signal (heading or
  message such as "Thank you for applying", or a confirmation-like final URL that differs from the pre-click one). The click
  returning is never proof. Otherwise `submission_unknown` (`no_confirmation_evidence`, `unexpected_redirect`,
  `click_error_or_timeout`, `browser_lost_after_click`, `browser_error_after_click`).
* **After `submission_unknown`**: never retried, never auto-reconciled. The user checks the portal or confirmation email and
  records `submitted` (evidence type `user_reconciled`, safe reference `user_report`; not portal evidence) or `not_submitted`.
  Only `not_submitted` frees the application for a new full fill, review and confirmation.
* **Browser**: released on cancel, `failed_before_submission`, confirmed `submitted`, reconcile and shutdown. After
  `submission_unknown` the window stays open for inspection (candidate values are dropped from memory).

## Persistence (table `application_submissions`, same SQLite file as job records)

Columns: `submission_id`, `execution_id`, `review_id`, `application_key`, `application_url` (no query), `company`, `job_title`,
`state`, `created_at`, `updated_at`, `attempt_at`, `finished_at`, `evidence_type` (`confirmation_text | confirmation_url |
user_reconciled`), `evidence_ref` (URL without query plus signal id, or `user_report`), `reason` (stable codes),
`verified_filled_count`, `manual_attested_count`. A row is written at preparation and updated at each persisted step;
`submitted` cannot be stored without evidence. At every application start (the FastAPI lifespan calls `SubmissionRepository.initialize()`; importing the module does not), `submitting` becomes `submission_unknown` (`process_restart`)
and unclaimed `preparing|ready_for_submission|awaiting_final_confirmation` become `cancelled`.

Never persisted: passwords, OTPs, cookies, sessions, form values, protected answers, candidate personal data beyond what the
review already holds in the job title/company, raw HTML, screenshots, logs. No cloud storage, no telemetry. Retention: no
automatic deletion (consistent with "never delete application history automatically").

## Prohibited actions and how they are enforced

Static tests parse the package: exactly one `.click` in the whole package (in `submit_executor.py`); no key press, type, fill,
check, select, upload, dispatch, evaluate, navigation, `submit`/`requestSubmit`, route, content/screenshot, cookie or storage
call; no logging, network, subprocess, file-write, thread or timer; `sqlite3` only in `repository.py`; no application startup
hook. Runtime tests count form POSTs received by the local receiver.

## Tests (`tests/test_application_submission.py`, real Chromium, local receiver)

Approval and identity (missing/unusable execution, expired, modified profile, tampered and forged approval, wrong title/path,
foreign host, changed structure); gates (changed value before and after the preview, unattested or empty manual field,
restricted and unsupported required fields, password/OTP/CAPTCHA/login before and after the preview, ambiguous/missing/
disabled/renamed submit control, hidden and non-submit buttons, foreign form action); explicit authorization (no submission
before confirmation, each flag required, bare request, digest binding, superseded and cross-review digests, changed page);
one-shot (one POST, duplicate callback, four concurrent requests, second execution of the same application, locked row in
the database, restart recovery, timeout/error/lost browser after the click, a worker timeout, unconfirmed outcomes in five
receiver modes, reconciliation both ways, cancel, blocked handoff and re-inspection, busy guards); state machine and repository;
persistence, privacy and static guarantees; HTTP and HTML flow. Mutation checks are recorded in `progress.md`.

## Known limitations

* **No live Greenhouse submission was performed, and none may be performed to demonstrate the feature.** Fixture and local-
  receiver results are not live results. Real portals differ (for example a confirmation that is shown in an iframe or an
  `application/json` flow); an unrecognised confirmation yields `submission_unknown`, never a false `submitted`.
* The confirmation vocabulary is small (three text patterns and a URL pattern). Unusual portals will need an SOP update.
* Required-field detection depends on discovery's `required` state; a field that discovery cannot recognise as required is
  not listed. Manual values are attested, not inspected, except for the non-restricted presence check.
* The comparison is strict: any answerable-field change on the page blocks and needs a new review. A handoff step that reveals
  new fields (for example a conditional question) therefore blocks. The only exception is a file the user attached themselves
  (above).
* A resume uploaded **by JobCopilot** (Milestone 8 `confirm_upload`) on a portal that then replaces the file input still blocks
  (`approved_field_missing`, `fields_removed`): the upload can no longer be read back. On Greenhouse, attach the file yourself
  instead. Not observed live.
* Only a `completed` execution can be submitted; a form handled almost entirely by hand (no automatically filled field) is
  `nothing_verified`. A `partial` execution is not submittable.
* Greenhouse pages that submit through script (no native form control, or a control outside a `<form>`) are not supported.
* `blocked` keeps the browser window open (deviation below); closing it needs the "Release browser" action or a new execution.
* Results are in memory plus the SQLite outcome row; a restart loses in-memory views but not the outcome.
* Live behaviour of the click, the real confirmation page and `submission_unknown` is unobserved; only a non-submitting live check was run (below).

## Deviations from the authorization text

* Section 9 says to release browser resources on block. A `blocked` submission **keeps the window open**, because the same
  authorization requires that a user can handle a CAPTCHA/login/manual step and then have the system re-inspect; closing the
  temporary, non-persistent context would destroy the form. The block is explicit, it is released by "Release browser", by
  cancel, by a new execution and at shutdown, and a blocked operation can never click.
* An internal `preparing` state was added before `ready_for_submission`, and `not_submitted` (an existing lifecycle name) for a
  user-reconciled negative outcome.
* (Corrected 2026-11-10 after review: the earlier deviation that importing `app.main` initializes the table no longer exists; see the correction below.)

## Review correction 1 — database initialization (2026-11-10)

Review finding: importing `app.main` created the `application_submissions` table and ran restart recovery as a side effect.
Corrected without changing the persistence contract (same table, columns, partial UNIQUE index, recovery rules):

* `SubmissionRepository.__init__` now has **no side effects** (it does not touch the file system or the database).
* `SubmissionRepository.initialize()` creates the directory, table and index if missing (idempotent), then runs
  `recover_interrupted()` and returns the number of rows recovered.
* `app/main.py` defines a FastAPI **lifespan** that calls `submission_repository.initialize()` at application startup. It
  launches no browser and submits nothing.
* Tests call `initialize()` explicitly (`build()` and the repository tests), so they are deterministic; a TestClient not used as
  a context manager does not run the lifespan. `test_importing_or_constructing_has_no_database_side_effect_and_lifespan_initializes`
  proves construction creates nothing, an interrupted `submitting` row is still `submitting` after import and construction,
  and entering the app's lifespan recovers it and creates the schema. Verified separately from an empty directory: after
  `import app.main` only `jobs` exists; after startup `application_submissions` exists too.
* Note: the Milestone 3 `JobRepository` still creates its own `jobs` table when it is constructed at import; that is accepted
  Milestone 3 behaviour and was not changed.

## Review correction 2 — regression and mutation re-run (2026-11-10)

Full regression after the corrections: `.\.venv\Scripts\python.exe -m pytest -vv --durations=10` - **431 passed, 1 warning in 1012.44s (0:16:52)** (430 before; +1 lifespan test). The one warning is the known `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`; no new warning. The run was slow because the machine was busy (the earlier 430-test run took 292-345 s). `.\.venv\Scripts\python.exe -m compileall -q app` - exit 0, no output. Focused run of the submission module before the full run: 67 tests.

Mutation re-run (round 2, `tests/test_application_submission.py -x`, harness restored every file and verified it): 11 of 11 killed - never releasing the browser on cancel/failure (R1) and after a confirmed submission (R2); claim without the awaiting-state guard (A1); no unique index (A2); no state guard for a duplicate callback or double click (D1); no lock lookup for a duplicate application (D2); restart not recovering an interrupted attempt (D3); no positive-result verification (U0); a failed click (U1) or a lost browser after the click (U2) reported as submitted; and a lifespan that does not initialize the store (L1). Round 1 (12 mutants) remains as recorded above.

## Milestone 11 correction — a persisted `submission_unknown` outlives the process (2026-11-12)

Found by the Milestone 11 recovery review: reconciliation needed the in-memory `_Op` of the process that clicked. After a
crash between the claim and the recorded outcome, startup recovery correctly turned the row into `submission_unknown`,
but `GET /submissions/{id}` then answered 404 and `reconcile` could never be called, so the partial UNIQUE index kept
the application locked for ever (every new attempt raised `DuplicateSubmissionError`). Correction, smallest form:

* `ApplicationSubmissionService._restore(submission_id)`: when an id is not in memory, a persisted row in a **terminal**
  state (`submitted`, `blocked`, `failed_before_submission`, `submission_unknown`, `cancelled`, `not_submitted`) is
  rehydrated as a read-only `_Op` (no preview, no browser, `browser_open` false, message "Restored from the local
  record after a restart…"). Rows that are not terminal are never restored, so nothing in flight is resumed.
* From a restored row only `view`, `cancel` (no-op release) and, for `submission_unknown`, `reconcile` are possible;
  `confirm` is refused by the state guard (409). The one `.click(` and the claim are unreachable.
* `reconcile` behaves exactly as before (user confirmation required, `user_reconciled` evidence, the lock is released
  only by `not_submitted`) and notifies the Milestone 10 tracker, whose `interrupted` run may now move to `submitted`
  or `not_submitted` for this one reason (see `architecture/application-tracking.md`).
* The history and detail pages of Milestone 10 link an unknown outcome to `/submissions/{id}`, which renders the
  reconcile form for the restored row.

Also verified in Milestone 11 (`tests/test_reliability.py`): a store failure after a confirmed click (`finish_attempt`
raising) leaves the row `submitting`, keeps the application locked, and the next start turns it into
`submission_unknown`; the in-memory view says `submitted` for the rest of that process only. A wizard page whose only
button is "Next" ends the final review `blocked` / `submit_control_name_unrecognized`; an iframe on the page and an
invisible reCAPTCHA reach the preview as warnings; closing the window during the final review ends
`failed_before_submission` / `page_not_open` with nothing claimed.

## Review correction 3 — supervised non-submitting live verification (2026-11-10)

Live non-submitting verification (2026-11-10, supervised, headed; page `https://job-boards.greenhouse.io/guidepoint/jobs/8893804002`; driver `.tmp/live_m9_nonsubmitting.py`; synthetic profile "Alex Example" in a temporary folder, empty resume folder so no resume exists or is uploaded; temporary SQLite file, not `data/`; `submit_executor.click_once` was replaced by a function that raises and `confirm` was never called, so no click was possible): discovery `partial`, 47 controls, only warning `iframes_not_inspected`, final page = the requested host and path, title "Job Application for Survey Data Automation Specialist at Guidepoint" (identity verified). Milestone 7 approval: 3 fields. Milestone 8: preview named Survey Data Automation Specialist at Guidepoint; filled and read back Email, Phone, LinkedIn Profile (3 of 3, 0 failed, 0 pre-existing); one restricted question ("Do you have the right to work in India?") was never touched. Milestone 9 `prepare`: state `awaiting_final_confirmation`; company and title identified; destination `job-boards.greenhouse.io/guidepoint/jobs/8893804002`, form action host `job-boards.greenhouse.io`; exactly one native control "Submit application" found; 3 filled fields re-verified by read-back; resume status "not uploaded by JobCopilot"; 14 unresolved required fields listed for attestation (First Name, Last Name, Resume/CV, free-text questions, one consent checkbox, and 7 comboboxes of which one is restricted); warnings `captcha_present_invisible` and `iframes_not_inspected` shown; the persisted row was `awaiting_final_confirmation` with no attempt time. Browser handoff: the window stayed open after the review was prepared and for a 10-second observation window; cancelling the review released it (`browser_open` false). No CAPTCHA challenge, login, OTP or network restriction occurred. **Nothing was submitted and no click was attempted.** Not exercised live: the click, the portal's confirmation page, `submission_unknown` handling (these exist only in fixtures); a real submit control was only located, never clicked.
