# Application Execution SOP (Milestone 8 — Application Form Filling)

## Goal and scope

**M15 integration note (2026-11-26):** current-page Workday text filling is a
separate, partially implemented flow under [Workday SOP](workday.md). It reuses
the locator/planner/executor/read-back helpers from this package but consumes
the signed page-bound review in the existing discovery browser. The Greenhouse
URL gate and the Milestone 8 service below still reject Workday artifacts.
No Workday dropdown/date/upload support or submission is enabled by this note.

Populate the supported fields of **one** Greenhouse application form from a verified Milestone 7 `ApprovalArtifact`,
under direct user supervision, read every value back from the live page, report the outcome per field, and hand control
back to the user. **JobCopilot never submits.** Authorized by the user on 2026-11-10; implemented the same day.

Out of scope (still prohibited): submitting, clicking any button, account creation, passwords, OTP, CAPTCHA handling,
protected-demographic or work-authorization fields, comboboxes, date-year inputs, multi-page wizards, bulk or concurrent
applications, LLM use, persistent browser sessions, persistent execution results, silent overwriting of existing values,
uploads other than the one approved resume.

## Module layout (`app/application_execution/`)

| Module | Responsibility |
|---|---|
| `models.py` | Contracts (`ExecutionView`, `ExecutionPreview`, `FieldResult`, `ConfirmRequest`, ...) and the explicit `TRANSITIONS` table. Views never contain candidate values. |
| `approval_gate.py` | The only entry for an approval. Calls `MappingReviewService.verify` and the new read accessor `approved_discovery`, then re-applies fill eligibility (`ineligibility`) to every approved entry. |
| `page_verifier.py` | Pure. Structural signatures, canonical page fingerprint, identity check, snapshot-versus-live comparison. |
| `locator_resolver.py` | Builds a selector from the *live* field's element id or name (strict character set), requires exactly the expected number of matches, visible and enabled, and detects pre-existing values. Read-only Playwright calls. |
| `resume_resolver.py` | Resolves the one approved resume file inside `candidate_data/resumes`, with extension, size and change checks. |
| `fill_planner.py` | Pure. Turns approved entries plus resolved targets into planned operations and per-field skip reasons. |
| `fill_executor.py` | The only module that changes a control: `fill`, `select_option(index=)`, `check`, `set_input_files`. |
| `readback_verifier.py` | Reads state back and compares; returns only `(ok, reason_code)`. |
| `browser_worker.py` | One thread that owns the `BrowserSession` for the life of one operation (Playwright's sync API is thread-bound, and the page must stay open across requests). |
| `service.py` | `ApplicationExecutionService`: state machine, one-at-a-time, orchestration, views. |
| `routes.py` | JSON API and Jinja2 plain-form pages (`app/templates/application_execution/`). |

Changes to earlier packages (minimal): `BrowserSession.open_interactive_page(url)` returns the live page;
`MappingReviewService.approved_discovery(artifact)` returns a copy of the reviewed discovery snapshot **only after full
verification** (no state change; the approval lifecycle and HMAC behaviour are untouched).

## Routes

| Route | Purpose |
|---|---|
| `GET /executions/new` | Page: enter a completed review id (the server looks up that review's own artifact) or paste an artifact. |
| `POST /executions` | Start. Body: an `ApprovalArtifact` (JSON) or a form with `review_id` / `artifact_json`. Verifies the approval, reopens and verifies the live page, builds the preview. 201 + `ExecutionView`, or 303 for a form. |
| `GET /executions/{id}` | `ExecutionView` (JSON) or the page (`Accept: text/html`). Before filling it re-verifies the approval. |
| `POST /executions/{id}/confirm` | Body `{"confirm_fill": true, "confirm_upload": false}`. Both default to refusal. Fills, reads back, returns the view. |
| `POST /executions/{id}/cancel` | Before filling: cancel. Mid-fill: stop after the current field. After completion: release the browser (results stay). |

HTTP codes: approval failures 403 `token_invalid`, 404 `unknown_review`, 410 `expired`, 409 `invalidated`/`not_complete`,
422 missing or malformed artifact; 409 busy, wrong state, or missing confirmation; 404 unknown execution; 403 cross-origin POST.
Page-level outcomes (gate, mismatch, failure) are **results**, returned as a terminal view, not HTTP errors.

## Lifecycle (explicit state machine)

```
approval_check -> page_verification -> preview_pending -> awaiting_execution_confirmation
    -> filling -> verification -> completed | partial
blocked | failed | cancelled   reachable from most states; all three, completed and partial are terminal
```

`TRANSITIONS` is enforced by `_transition` (an illegal one raises). `filling` cannot be entered except from
`awaiting_execution_confirmation`, which is reachable only through a verified page and a built preview; `completed`
cannot be entered except through `verification`. A failed approval check at start raises an error and creates no operation.

## Step 1 — Approval verification

`verify_approval` accepts only a validated `ApprovalArtifact`. It runs `verify` (signature, review, expiry, profile and
rules freshness, own-artifact match) and `approved_discovery`. It then checks the snapshot is usable (not blocked or
failed, ids and field counts agree, every approved id belongs to the snapshot, at least one approved field) and that the
reviewed URL is an allowed Greenhouse URL. Rejected: missing, malformed, tampered, expired, invalidated, wrong-process
(`token_invalid`, because the key is per process), changed profile, changed mapping rules/mapping, edited approved value,
another discovery. A client flag is never read. The approval is re-verified at start, on every view before filling, and at
confirmation.

## Step 2 — Live page verification (critical boundary)

The Milestone 7 discovery was client-supplied and unsigned, so the approval proves what the user reviewed, not that the page
is genuine. Before any field changes:

1. The exact reviewed URL (`requested_url`) is reopened (`open_interactive_page`) in a temporary, non-persistent context.
2. A fresh read-only discovery (the Milestone 5 scan and builder, unchanged) is taken. Its gates apply: visible CAPTCHA,
   password, OTP, login-like path, or a host change give `blocked` (`captcha_challenge`, `password_field`, `otp_field`,
   `login_required`, `unexpected_redirect`). The browser is released; nothing is retried or bypassed.
3. The final URL must be an allowed Greenhouse URL (`redirect_host_not_allowed`), and the identity must match the reviewed
   page: same host, same path, same title (`host_changed`, `path_changed`, `title_changed`). Query strings are ignored.
4. **Structural comparison** (`compare_structure`). Discovery ids and field ids are run-specific and are never compared.
   Each answerable field is reduced to a signature (control type, html type, label and label source, name, element id,
   form index, required state and evidence, options, multiple, accept, visibility, disabled, discovery status, sensitive,
   issue codes) and hashed (canonical JSON, SHA-256). Informational fields (hidden inputs, buttons, CAPTCHA response
   helpers) are excluded because they are volatile.
   * every approved field needs exactly one live field with the same signature: otherwise `approved_field_missing`,
     `approved_field_changed` or `approved_field_ambiguous`;
   * a live approved target that is restricted is `approved_field_restricted`;
   * the multiset of answerable signatures must be identical: a field that appeared or vanished (for example a new
     restricted question) gives `fields_added` / `fields_removed`.
   Any problem **aborts the whole operation** (`blocked`); nothing is filled and a new discovery and review are required.
5. The page fingerprint (host, path, sorted signature digests) is stored for the preview.

Selectors are never client-supplied and never arbitrary JavaScript: only the live, structurally verified field's id or
name, which must match `^[A-Za-z0-9_\-:.\[\]]{1,200}$` (anything else is `no_stable_locator` and stays manual).

## Step 3 — Locator resolution and planning

Per approved field, in order (first hit wins): restricted/unsupported/incompatible/empty-value re-check
(`ineligibility`); locator problems (`no_stable_locator`, `locator_missing`, `locator_not_unique`, `not_visible`,
`not_enabled`, `locator_error`); **pre-existing value** (`preexisting_value_requires_review`; the value is never exposed,
overwritten or reported; unknown state is treated as pre-existing); value validation (the Milestone 7 correction rules:
email shape, phone characters, http(s) URL, control characters, length; select and radio need exactly one enabled option
equal to the approved label, otherwise `option_unavailable`; the first option is never a default).

| Control | Operation | Read-back |
|---|---|---|
| text, email, tel, url, textarea | `fill` | `input_value` equals the approved value (line endings normalized) |
| select | `select_option(index=)` of the unique approved option | exactly one `option:checked` with that label |
| radio group | `check` on the approved member | exactly that member checked |
| checkbox group | `check` on the approved member only (others untouched) | that member checked |
| single checkbox | `check`, only if the approved value equals the checkbox's own label exactly | checked |
| file | `set_input_files` (see below) | the input reports the approved filename |

A checkbox is never unchecked and a yes/no is never inferred. Note: the Milestone 6 mapper does not currently propose any
checkbox value, so checkbox support is exercised in tests with a patched mapper and is dormant in normal use.

## Resume upload

Supported, because the profile has `resume_references` (`label`, `path`) and the Milestone 6 mapper already produces
an artifact reference (`resume_references[0]`, only when exactly one reference exists). `resolve_resume`: the artifact
entry must name `resume_references[<i>]`; the profile is reloaded and its fingerprint must equal the artifact's
(`resume_reference_invalidated`) and the label must match the approved value; the path must be relative and free of `..`,
drive or absolute forms (`resume_path_rejected`); it must resolve (symlinks followed) inside
`<base>/candidate_data/resumes` and be an existing, readable file; its extension must be in the intersection of the input's
`accept` attribute and `{.pdf,.doc,.docx,.rtf,.txt}` (with no `accept`, the default set) (`resume_extension_not_accepted`);
size at most 10 MB. The preview shows the **filename** and destination label only; the path is never shown or logged. The
file's bytes are hashed at preview and re-checked at fill time (`resume_file_changed`). The upload happens **only** if the
confirmation carries `confirm_upload: true` (otherwise `upload_not_confirmed`, left manual). Cover letters and other files
are never uploaded. Any failure leaves the file input manual. No profile schema change was made.
*Greenhouse may send an attachment as soon as it is selected, which is why the upload needs its own confirmation.*

## Step 4 — Preview and confirmation

The preview lists job title and company (derived deterministically from a title of the form
"Job Application for X at Y", otherwise "not identified"), page title, approved URL (no query), approval status, eligible
count, fields that will be filled, skipped, manual, restricted and pre-existing-value fields, the upload (filename and
destination), and a fingerprint prefix. It contains no candidate values (the user saw them in the Milestone 7 review).
Nothing on the page has changed at this point (tested: no events, empty values).

`confirm` requires `confirm_fill: true` (`ConfirmationRequiredError`, 409, otherwise), the state
`awaiting_execution_confirmation` (a duplicate or late confirm is a 409), and a fresh approval verification. Starting does
not imply permission to submit.

## Step 5 — Filling and verification

Immediately before changing anything the page is re-inspected without reloading: gates, identity, fingerprint equal to the
preview's (`page_changed_since_preview`), structure comparison, fresh locator resolution. Only fields that were in the
confirmed preview can be acted on (`changed_since_preview` otherwise). Fields run in page order; before each one the
service checks that the page is open and still at the reviewed location, honours cancellation, and re-checks for a
pre-existing value (the user may have typed since). After each fill the value is read back. The first failure
(`fill_error`, `verification_mismatch`, `page_changed`) **stops** all further operations (remaining fields are
`not_attempted`) and is never retried, because the control's state is uncertain. State `verification` then re-reads every
filled field once more to catch late page scripts that rewrote a value.

Outcome: `completed` only if at least one field was attempted and every attempted field is verified; `partial` if some are
verified but something failed, was cancelled, or nothing could be filled; `failed` if nothing is verified after an error;
`cancelled`; `blocked`. `all_attempted_verified` is true only for a clean `completed`. Skipped, manual, restricted,
unsupported and pre-existing fields still need the user.

## Statuses

`filled_verified`, `skipped` (with a reason), `preexisting_value_requires_review`, `manual_required`, `unsupported`,
`restricted`, `failed`, `verification_mismatch`, `not_attempted`. Reasons are stable codes (no values, no paths).

## Browser resources and handoff

* Temporary, non-persistent Chromium context; no cookies, storage state, profiles, screenshots or page HTML are kept.
* A gate, a mismatch, a block, a cancel, a navigation failure, a launch failure or a shutdown releases the browser
  (context, browser, Playwright). Cancelling mid-fill sets a flag checked between fields.
* After `completed`, `partial` or a `failed` fill with a live page, the window is **left open** (headed in the real
  application: `BrowserSession(headless=False)`) so the user can inspect, correct and submit manually. `cancel` on a finished
  operation releases it. Starting a new operation releases an idle one; one that is still filling gives 409. The process
  releases everything at exit (`atexit`).
* Operations and results live only in memory (the last 5 are remembered; candidate values are dropped on every terminal
  state). No SQLite, files or logs.

## Prohibited actions and how they are enforced

Never click, press a key, dispatch an event, run page scripts, navigate after the initial open, uncheck, or submit. Static
tests (`test_package_never_clicks_submits_runs_scripts_or_keeps_browser_state`, `test_only_the_executor_may_change_a_control`,
`test_package_has_no_sqlite_file_write_logging_or_environment_access`) parse the package source and fail on any such call or
on `sqlite3`/`logging`/`open`/`os` use; runtime tests record DOM events (`SUBMIT`, key events, button clicks) on the page.

## Tests (`tests/test_application_execution.py`, 75 cases, real Chromium on synthetic pages)

Pages are served at a fake Greenhouse URL through Playwright request routing, so no external network is needed for them.
Covered: approval (missing, malformed, tampered, modified value, expired, changed profile, changed mapping, other process,
invalidated or expired between preview and confirm); live page (changed path, changed title, final URL outside Greenhouse,
login-like location, changed label, missing field, new restricted question, duplicate locator, change after preview);
filling (text, email, tel, url, textarea, select, radio, checkbox, checkbox group, unavailable option, incompatible control,
empty value, pre-existing and later-typed values, combobox, date-year, password, work authorization, sponsorship, gender);
resume (confirmed upload, no upload without its own confirmation, missing file, traversal, absolute paths, wrong extension,
oversize, reference changed, file changed after preview); read-back mismatch, final verification pass, fill error, partial,
CAPTCHA, password, OTP, login, launch and navigation failure, cancel before and during filling, duplicate start and confirm,
supersede, shutdown, release; the state machine; API and HTML flows; static and persistence guarantees (no files, SQLite,
log values, profile bytes unchanged).

Redirect handling note: Chromium follows a fulfilled 3xx internally and the redirected request bypasses Playwright routing
(it reached the real network in an experiment), so redirects are not simulated by 3xx responses. A changed location is
simulated with `history.replaceState`, and the cross-host redirect verdict is tested directly on a synthetic scan.

## Known limitations

* No **live Greenhouse** filling run has been performed. Per the authorization, a live run needs direct user supervision in
  headed mode with synthetic data; fixture results must not be read as a live result.
* A late-rendering widget can make two discoveries differ (for example a widget that appears after the 2-second wait), which
  aborts with `fields_added` or `fields_removed`; the remedy is a new discovery and review.
* The comparison is strict: any answerable-field change anywhere on the page aborts the operation.
* Only the main frame is inspected; iframes, multi-page wizards, comboboxes, date-year inputs and custom ARIA controls stay manual.
* Checkbox support is dormant until a mapper rule proposes checkbox values.
* A field with a pre-existing value is skipped; there is no separate correction flow for it yet.
* `has_existing_value` treats any read failure as "pre-existing" (fail closed).
* Greenhouse file inputs that are visually hidden are reported `not_visible` by discovery and stay manual.
* Results are transient; a restart loses them and invalidates every approval.

## Milestone 11 reliability corrections (2026-11-12)

Found by the Milestone 11 closed-window probe: after the user closed the headed window, every view still reported
`browser_open: true` (the check only asked whether the worker **thread** was alive), so a blocked final review told the
user to "check the page again" against a window that no longer existed. No false success was ever produced (the
subsequent steps ended `failed`/`blocked` with 0 fields and 0 POSTs); the misrepresentation is what was corrected.

* `BrowserWorker.probe(function)` runs a short read-only check **only while the worker is idle** and returns `None` when
  a browser step is queued or running (a probe never waits behind a fill and never closes a browser that is in use).
* `ApplicationExecutionService._page_alive(op)`: the worker must be open and, when idle, the live page must answer a
  read-only call (`page.is_closed()` plus `page.title()`, because the close event of an externally closed window is
  only delivered on the next round trip). A page that does not answer releases the worker and drops the handoff. A
  probe timeout counts as "in use", never as "closed". It backs `browser_open()` (used by every execution and
  submission view and by the tracking detail page) and `handoff()` (Milestone 9 input).
* `view()` and `confirm()` in the pre-fill states require the browser: a closed window ends the operation `failed`
  with the new reason code **`browser_closed`** before anything is attempted (the Milestone 10 run follows).
* A worker timeout (120 s on page verification, 300 s on filling) now sets the operation's cancel flag, so an
  overrunning browser step stops at its next check instead of continuing unobserved; a preview built by a step that
  overran page verification is discarded. The outcome is `failed` / `browser_error`, as before.
* `_Operation.live_page` keeps the page handle (no candidate values) after `wipe()` so the probe still works for a
  completed fill whose values were dropped from memory.

Behaviour that was verified unchanged: closed window before confirmation → `failed`, nothing filled; after a completed
fill → results kept, no window, Milestone 9 preparation refused ("The filled page is no longer open"); during the final
review → `failed_before_submission` / `page_not_open`, row updated, nothing claimed, 0 POSTs. A launch failure, a
navigation timeout (route never answered, 1.5 s session timeout) and a network failure (`connectionfailed`) all end
`failed` / `browser_error` with the browser released. Tests: `tests/test_reliability.py`.
