# Workday reconnaissance and implementation boundaries

## M16 run tracking (authorized 2026-11-28)

Completion confirmed by the user on 2026-11-29 ("milestone completed"). The
following live evidence gaps are retained; confirmation authorizes full
regression and closure records, not new support claims or M17 implementation.
Workday persistence now resides in `application_tracking/repository.py`; event
contracts remain in `workday.py`. This preserves the existing repository-only
SQLite boundary. Closure verification details are in the current handoff.

Interim verification 2026-11-29: a supervised Mavenir session recorded reviews
of four steps in one run. The user navigated between steps and signaled readiness;
one authorized My Information fill preserved seven existing values, with zero
verified writes. No live upload or submission was made. Review and a successful
new write remain unverified live. The manual report and failure/restart cases
have synthetic evidence only. The user's explicit document request permits this
interim update, not milestone acceptance or full regression.

The user's instruction "Start with Milestone 16" authorizes multi-page tracking
and reliability work. It does not accept M15 or authorize M17. One successful
Workday browser opening starts one local run anchored to the supplied posting.
Manual page changes keep that run; each new page review and fill attempt is a
separate timeline entry. Revisiting a step records another review rather than
overwriting its history. Fixed page markers, opaque review ids, timestamps,
result states and counts are persisted; field labels, values, filenames, page
content, credentials and sign-in state are not.

Workday tracking uses separate SQLite tables in the existing database so the
Greenhouse state machine and submission records retain their existing meaning.
Active runs become interrupted on process startup, with no browser restoration
or fill retry. Explicit closure records closed; an inspection failure records
session_lost. A gate records blocked inspection, never application completion.
Fill exceptions record uncertainty, never success. Expired/stale/consumed
approvals still fail through the existing review gate. A tracking failure is
shown in the browser UI and history; it does not authorize another fill attempt.

History includes per-review progress and a separate manual submission report.
The report never establishes technical submission or changes browser state.
No Workday navigation/submission, final-summary scan, saved-answer feature,
dependency or credential persistence is added. Supervised live end-to-end
verification stops before Submit and requires the user to sign in, navigate
and confirm readiness. Fixture checks must be reported separately. Full
regression and routine status/handoff updates await completion confirmation.

## M15 control implementation amendment (2026-11-28)

M15 remains in progress. Phone Device Type was verified through Playwright MCP:
the exact My Information button opens a linked listbox; Fax, Landline, Mobile and
Pager are enabled; Select One is disabled. Selecting the explicitly requested
Mobile updates the caption; menu closure is asynchronous. Toggling the button
opens/closes the menu without changing the selection. No other dropdown inherits
this evidence. Discovery may expose this exact shape as a select with
`html_type=workday-phone-type`; execution must compare the live options with the
reviewed list before selecting, preserve any non-placeholder caption and wait
for closure before read-back. Widget clicks are confined to the scoped adapter.
This amendment supersedes the older text-only and blanket no-click statements
below. The static guard permits only the adapter's phone button/option clicks
and scoped date/upload writes; navigation, Save, Add and Submit remain forbidden.

The date/upload implementation uses explicit structural markers, not
generic custom-control support. Full month/day/year groups on non-repeatable
question pages use ISO YYYY-MM-DD approval, preserve every populated segment and
verify all segments. Calendar controls and partial/repeated dates remain manual.
Matching values do not pass read-back while the widget or its field container
reports an invalid state or a visible validation error. Results expose only the
fixed `portal_validation_error` reason, never the portal's error text.
My Experience review is resume-only: no employment/education/language filling.
Resume upload requires its own checkbox, the approved profile reference, safe
local file resolution, a filename preview, unchanged bytes, preserved accept
restrictions and positive attachment read-back. A preview is bound to its review
and exact file; a changed or unpreviewed file cannot be uploaded.
Live structural/read-only checks on 2026-11-28 confirmed the full-date group and
stable, calendar-valid read-back of its pre-existing values. My Experience had
one existing attachment with `file-upload-item`, `file-upload-item-name`,
`file-upload-successful` and `delete-file` markers; the native file input was
empty despite the successful attachment. Any attachment item means no overwrite.
Upload verification requires one item with the exact approved filename and its
visible success marker. Filename text alone cannot establish portal acceptance.
The existing date and attachment were preserved. No automated date write or
resume upload was performed live; those write paths remain fixture-verified.
The user separately approved one live My Information Next click and one live
My Experience Save and Continue click for this inspection; both were performed
once through MCP. No navigation action is added to the production adapter.
Routine status/handoff updates and full regression still await user
confirmation of milestone completion.

## Current M15 workflow (2026-11-26, authorized and in progress)

This section supersedes historical "no filling"/"M15 unstarted" statements below.
M15 is not complete or accepted. M15.2 is implemented and focused-tested;
dropdowns, dates and separately confirmed resume upload remain unsupported.
M14 acceptance is not recorded. M16/M17 and repeated work/education are unstarted.

### Approved text filling

1. Open one posting in `/discovery-browser`, sign in and navigate manually.
2. Choose **Review current Workday page** directly: it scans/maps the captured
   My Information, Application Questions or Voluntary Disclosures step. Standalone
   Scan is optional diagnostics and invalidates an earlier review.
3. Review eligible proposals, approve/correct/reject as appropriate, then complete
   the review. No bulk approval or new saved-answer behavior is implemented here.
4. Check the displayed values, explicitly confirm filling and choose **Fill approved
   fields on this page**. `POST /discovery-browser/fill` accepts one `review_id`
   and `confirm_fill=yes`; it rejects cross-origin requests. No client-supplied
   selectors, fill values or artifact are used by this route.
5. Inspect results and manual fields. Navigate yourself and obtain a new review
   per page. Never retry a consumed review after uncertainty.

`DiscoveryBrowserService.fill_review` consumes the completed server-owned signed
review with review-lock then browser-lock ordering. The worker does not call the
review service. It uses the existing page, never reopens the reviewed URL, and
delegates to `workday_fill.fill_text_fields`. Only supported text/email/tel/url/
textarea targets are eligible. Shared planning, locator, executor and read-back
helpers enforce compatibility, validation, uniqueness and no overwrite. Other
controls remain manual even if the shared Greenhouse executor can handle them.

Provider/step, safe URL, gates, structure and browser revision must remain bound.
They are checked before writes; expiry/revision are checked again immediately
before writing. Values populated since planning are skipped. Read-back runs
immediately and in a final pass. Mismatch or uncertainty stops remaining writes;
an incomplete final verification does not report a completed verified fill.
One attempt consumes the review, including timeout/failure. Results contain
labels/statuses/reasons and a manual-handling count, never approved/actual values.
`verified` refers to approved writes, not completion of the whole application.

### Verification and limits

M15.2 checks discovery, review and execution Python modules, including new nested
modules, common indirect browser references and scripted navigation/submission.
Read-only scripts are confined to scanners and control writes to the shared
executor. Initial posting navigation and the separate Greenhouse submission
package are outside this guard. All clicks are currently forbidden; future
verified dropdown actions need narrow allowances while Next/Save/Add/Submit
remain forbidden. A static source guard is not a sandbox or formal verification.

Latest focused fill/static run: 32 passed, 1 known Starlette warning in 51.20s;
standalone static run: 17 passed in 0.78s. Compilation and four synthetic UI
checks passed. No M15 regression or live automated filling/upload ran.

Supervised My Information captures show Phone Device Type's button-to-listbox
association via temporary `aria-controls`, four enabled options, one disabled
placeholder and menu closure after the user's selection. The old recorder redacts
option/caption text: exact choice and read-back are unverified. Dates/uploads
were not observed in this session. Evidence/next actions: `CHATGPT_HANDOFF.md`.

The replacement `.tmp/m15_verify_session.py` reloads `.tmp/m15_probe.py` per
explicit command while keeping its own temporary sign-in. It is read-only,
currently handles My Information/Phone Device Type only, and emits counts/booleans
rather than answer values. Synthetic checks passed; live use awaits the user's
**"new menu ready"** in the new window. Never generically scan a Review summary,
export credentials or treat this probe as production fill support.

This interim documentation update was explicitly requested. Regression and routine
status/handoff updates otherwise wait for user-confirmed milestone completion.

## Profile mapping amendment (user-authorized 2026-11-26)

The user supplied a legacy profile and requested pending mappings. Optional
`location.address_line1`, `address_line2`, `address_line3`, `postal_code` now map
the exact observed text labels. Older profiles remain valid with these absent.
The supplied source has address lines 1–2 and postal code; no line 3/local-name/
extension/preferred-name/consent fact is invented. Existing facts and answers
remain intact. `What are your salary expectations?` is an observed exact alias
for the existing salary preference, supporting text/textarea.

`app/candidate_profile/enrichment.py` selects only address facts, answer-bank
entries and explicit current salary/relocation facts from the supplied legacy
shape. It treats embedded instructions as inert data. Known human provenance
becomes user-supplied/verified; unknown or AI provenance stays unverified. Credential
answers are excluded. Exact-question conflicts retain the existing local answer
and are counted; a caller must resolve them before applying the source merge.
Current salary is stored as amount plus supplied currency with no inferred period;
relocation uses the supplied boolean as Yes/No for the observed exact question.
The canonical profile is saved atomically with ProfileService. The source stays
unchanged; its other facts remain in that original file and existing profile.

This is profile/mapping work only. Country/phone-code/device-type dropdowns,
date widgets, consent controls, repeated employment/education and unobserved
steps remain manual. No browser navigation, fill/upload or submission code is
added; M15–M17 are unstarted. Approval and credential gates and BLAST §17 stay
unchanged. Earlier dated schema-gap statements below describe the M14 baseline.

Verification: full regression **572 passed, 1 known warning in 866.12s**, compilation
passed. Synthetic enrichment/Workday integration tests passed. The actual private
profile produced 7 My Information and 2 salary-question proposals through local
intercepted fixtures; candidate values were not printed or filled. The original
source stayed unchanged. This establishes mapping/review behavior, not live Workday
interaction. Missing/unsupported/deferred controls remain manual.

Status, 2026-11-25: The user accepted Milestones 12 and 13 and authorized
Milestone 14. The section below supersedes historical mapping/review gates.
This document governs the supervised reconnaissance workflow and records the
boundaries for later implementation. M13 adds current-page discovery only;
Workday filling remains unavailable.

## Milestone 14 mapping and page review

`POST /discovery-browser/review` runs a new server-owned scan in the same
temporary browser, then starts the shared `MappingReviewService`. It accepts only
the observed, visible My Information, Application Questions or Voluntary Disclosures
marker, exactly one at a time, and usable discovery. My Experience is deferred
because repeatable sections are out of scope. Unknown steps, Self-Identify, chooser,
Review summaries, unsupported providers and blocked/failed scans refuse review.
No generic progress caption or summary answer is read to identify the step.

The existing alias registry maps `Given Name(s)` to the explicit first-name fact;
Family Name, Email/Email Address, Phone Number and City reuse existing aliases.
There is no name splitting. Street address, postal code, local names and extension
have no schema fields and are explained as manual. Country dropdowns, country-code
search and other unverified widgets remain unsupported, even if a matching fact
exists. No profile schema, facts, dependencies or execution behavior are changed.

The review uses the existing decisions, one-live-review rule, whole-profile/rules
checks, 60-minute expiry, HMAC artifact and tombstone lifecycle. Its snapshot digest
also incorporates a hash of provider, safe opening/final URLs, observed page marker,
discovery status/issues and every field's structure/classification (excluding scan
ids and times). The browser session revision is captured by a freshness callback.
Every view, decision, completion and verification rechecks the current page read-only,
without the initial scan delay or widget interaction. A changed marker, URL, fields,
gate, failed inspection, closed window, explicit rescan/close or superseding review
discards earlier decisions and approval. Callbacks are wiped with the session.
Current control values are excluded; this is a structure check, not fill/read-back
verification. Changes which occur and are reversed between checks are not observed.

Generic `POST /reviews` cannot start an unbound Workday review: use the browser
route. The approval is covered by the existing signature, and the unchanged
Greenhouse execution URL gate refuses Workday artifacts. No filling, upload,
navigation, Save/Add/Next/Submit action or multi-page tracking is added. Review
responses from the app are `Cache-Control: no-store`; state remains transient.

BLAST §17 takes precedence over M14's historical category/page exclusion wording.
The shipped category switch stays dormant; no blanket exclusion is introduced
for Voluntary Disclosures. Explicit verified reusable answers can propose supported
fields under the existing rules; no authorization or demographic fact is inferred.
Enabled categories and credentials still refuse proposals/approval. Self-Identify
has no accepted structure marker and remains manual. M15–M17 are unstarted.

Verification, 2026-11-25: 19 new synthetic M14 tests passed; full regression
`python -m pytest -q -p no:cacheprovider` (venv) returned 556 passed, 1 known
Starlette warning in 563.52s. Compilation passed. Offline UI checks and visual
inspection passed at 1280/390px. No new live Workday validation was performed;
the implementation awaits user acceptance and all earlier evidence gaps remain.

Authority: [BLAST.md sections 16–17](../BLAST.md),
[task plan](../task_plan.md), and the accepted
[M12.2 facts and fixture record](../tests/fixtures/workday/README.md).
The existing [browser/discovery SOP](browser-and-form-discovery.md) remains the
reference for Milestone 5's implemented scanner and gates.

## Evidence and its limits

The observations are from Mavenir posting `R0016290-1`, supervised on
2026-11-22 and 2026-11-23. They establish this application's visible structures,
not a contract across employers or proof that controls can be filled safely.

| State | Evidence | Observed page identity |
|---|---|---|
| Application chooser | `.tmp/workday_recon/mavenir-20261122-210143/01-first-application-page.json` | Start Your Application; anchors with role button marked `autofillWithResume`, `applyManually`, `useMyLastApplication`; posting Apply marked `adventureButton`. |
| My Information | Same folder, `02-my-information.json` | `applyFlowPage`, `applyFlowMyInfoPage`; progress shows step 1 of 5. |
| My Experience | `.tmp/workday_recon/mavenir-m12-2-20261123-085753/01-my-experience.json` | `applyFlowMyExpPage`. |
| Application Questions | Same fresh folder, `02-application-questions.json` | `applyFlowPrimaryQuestionsPage`. |
| Voluntary Disclosures | Same fresh folder, `03-voluntary-disclosures.json` | `applyFlowVoluntaryDisclosuresPage`. |
| Review | User confirmation only | User reached Review without submitting and reported Back / Submit. No DOM capture or verified automation ids. |

The four captured wizard pages contain no form element, password input, iframe
or open shadow root. Only My Experience contains a file input. The chooser has
one uninspected LinkedIn iframe; its host/title are recorded in the facts record.
Absence on these pages does not establish absence on other states or employers.
Sign-in, OTP, CAPTCHA, session expiry and sign-in redirects were not observed.

The early captures share the posting path. Application Questions and Voluntary
Disclosures share a locale-prefixed path ending `/apply/applyManually`. Exact
query-stripped URLs are in the facts record. URL alone cannot identify these
wizard steps. No general redirect or provider-detection rule is implemented or
verified by this reconnaissance. Page markers are evidence for future work,
not guaranteed unique or stable selectors.

## Supervised read-only reconnaissance procedure

1. Confirm the user is present and supplies the employer posting URL. Use the
   current corrected `.tmp/workday_recon.py`, in a fresh non-persistent headed
   browser. The recorded launch command, from the project root, is:

   ```powershell
   .\.venv\Scripts\python.exe .tmp\workday_recon.py '<user-supplied Workday posting URL>' --site '<employer>'
   ```

2. The tool opens that URL once. Afterward the user alone chooses Apply, handles
   sign-in/account creation/OTP/CAPTCHA, enters answers, attaches files and uses
   Save, Add, Next or Back. JobCopilot never clicks, types, focuses, scrolls,
   navigates or submits after initial navigation during this workflow.
3. Wait for the user's explicit page-ready signal. Do not request snapshots
   during credential entry or an access gate. A blocked or failed discovery is
   a handoff result, not permission to fill, retry an action or bypass a gate.
4. At the terminal prompt, send a non-personal page name followed by Enter.
   The tool scans the current open page without navigation, recording a Milestone
   5 report and structural markers. It saves JSON under
   `.tmp/workday_recon/<site>-<timestamp>/`; it does not save raw page HTML.
5. Inspect structural metadata and check for truncation, page identity, required
   evidence and privacy defects before making any support claim. Keep scanner
   classifications separate from verified Workday support. A custom widget's
   child input can look like ordinary supported text to the generic scanner.
6. Record facts and unknowns per page; hand-write minimal, blank local HTML
   fixtures. Preserve useful labels, roles and marker relationships; explicitly
   document simplified nesting, omitted controls and replaced generated ids.
   Never export live candidate values into fixtures or application storage.
7. Stop the generic snapshot workflow before Review: its answer summary is not
   approved as structural evidence. The current Review evidence is user-reported
   navigation labels only. Any later inspection needs a method that excludes
   summary answers from saved output. Never infer Review DOM or invent a fixture.
8. Leave browser control with the user. A confirmed `q`/normal exit closes this
   temporary session; closing it loses sign-in state. Do not persist or export
   cookies, local storage, credentials, OTPs, authentication state or profiles.
   Do not terminate an existing user-controlled session merely to update docs.

The 2026-11-22 process held an older scanner and must never capture more pages.
Restarting a corrected tool requires a fresh process, not merely editing its file.
The corrected scanner omits instruction/error text and redacts dropdown captions.
An earlier capture leaked a selected answer in `promptAriaInstruction`; it was
removed and the synthetic privacy check was expanded. That check covers eight
planted values, not all possible future page markup. Stop and correct any new
leak before further captures; do not claim universal sanitization.

If navigation fails, report the environment and error accurately. The sandbox
launch on 2026-11-23 failed with `ERR_NETWORK_ACCESS_DENIED`; a separately
authorized network-enabled launch reached the page. Do not change network,
browser security or authentication settings to bypass a failure. Local fixture
success does not establish external navigation success.

## Observed controls and interpretation

| Pattern | Observations | Interpretation for future work |
|---|---|---|
| Text and checkbox controls | My Information has legal/local name, address, phone and extension inputs; preferred-name checkbox. `aria-required=true/false` is explicit on many controls. Hidden SMS/WhatsApp consent checkboxes also appear. | Preserve visibility and label/required uncertainty. Markup alone does not authorize filling, changing consent, or deriving candidate facts. |
| Dropdown buttons | Country, Phone Device Type, education/language and questionnaire controls use type=button with `aria-haspopup=listbox`; some have invisible text helpers. | Menus/options were not opened. Helpers are not standalone answer fields. Selected captions must not become labels or available choices. |
| Search/selection widgets | Country Phone Code, school and field-of-study inputs are nested in `multiSelectContainer` / `multiselectInputContainer`; country code includes a selected-item list. | Search results and selection behavior are unverified. A selected-item list is not a list of available options. Do not treat the input as free text merely because M5 does. |
| Dates | `dateInputWrapper` role group; work dates have month/year spinbuttons, education year only, availability and birth date month/day/year. `dateSectionMonth-input`, `dateSectionDay-input`, `dateSectionYear-input`, matching display divs and `dateIcon` role button. | No native date input observed. Calendar, editing, ranges, validation and read-back remain unverified. |
| Questionnaire labels | `formField-<opaque-id>` / `richText`; controls `primaryQuestionnaire--<opaque-id>`; legend-based labels. Salary text/textarea and nine custom dropdown questions observed. | Do not hard-code opaque ids as portable question identities. Questions/answers remain separate; no answer inferred from a label. |
| Repeated sections | Work, education and language ids have observed numeric prefixes; four `add-button` markers. | Stable numbering, add/remove behavior and section association unverified. Repeatable-section filling is deferred by the approved scope. |
| File upload | Visible `select-files` button, id `resumeAttachments--attachments`, inside `file-upload-drop-zone`; hidden file input `file-upload-input-ref` under `attachments-FileUpload`. | No upload, accept restriction, attachment transition or read-back verified. Never infer successful attachment from these markers. |
| Navigation | `pageFooterNextButton`, and on later captured pages `pageFooterBackButton`. | User-only controls. Review's Submit has no verified DOM selector. Greenhouse controlled submission must not be extended to Workday. |

For dropdowns, selected captions/aria-labels can be answers. Label evidence must
come from an associated label/legend, excluding references to the control's own
caption and instruction/error descendants. This is a constraint for future
discovery, not a Workday discovery implementation delivered by M12.

Required state must retain its evidence: native `required`, `aria-required`,
visual asterisk, or unknown. Captured dropdown buttons have no native required
or aria-required marker even where the label has a star. A visual marker alone
does not establish native browser validation. Exact field facts are maintained
in the accepted fixture README rather than duplicated as a new schema here.

## Unsupported and unverified behavior

All Workday mapping/filling/execution remains unavailable. The existing
`POST /form-discoveries` API still validates Greenhouse URLs; M13 adds the
separate browser UI described below. In particular,
none of these may be promoted to supported Workday automation from M12 evidence:

- Custom dropdown options, search results, selection, clearing or read-back.
- Calendar/date editing, ranges, validation or read-back.
- Upload action, file restrictions, replacement chips or attachment verification.
- Repeated work/education/language creation, deletion, identity or filling.
- Review DOM, edit controls, final validation, submission or confirmation evidence.
- Authentication, OTP/CAPTCHA, account creation, expiry recovery or session reuse.
- Iframe/shadow-root inspection, hidden helpers and controls revealed by actions.
- Other employer variations or any unobserved wizard page, including Self-Identify.

Unknown controls stay unsupported/manual in later adapters until independently
verified and authorized. Existing M5 `supported`/`ambiguous`/`informational`
counts are reconnaissance output; they must not silently become Workday support.

## Safety rules and later milestone boundaries

Credential restrictions and discovery gates remain active. Password, OTP, login,
visible CAPTCHA or uncertain state requires handoff. Invisible CAPTCHA remains
the accepted warning-only case; no warning is not proof of absence.

BLAST section 17 takes precedence over the older question-category language in
the V2 proposal: the restricted-question registry is currently dormant, while
credentials remain restricted. This SOP does not reactivate categories or add
a page-level exclusion. Any later Workday mapping must respect the then-current
rules, verified facts, approval requirements and forbidden mapping sources; it
must not infer authorization, sponsorship, demographics or consent. The older
M14 checklist wording is not a new implemented restriction.

| Later milestone | Boundary, not implemented or authorized by M12.3 |
|---|---|
| M13 | Read-only current-page trigger and provider-specific discovery behind the adapter boundary; existing gates retained and Greenhouse unchanged. |
| M14 | Mapping and review per page, using approved profile facts and current safety rules. |
| M15 | Approved supported fields only, no overwrite, browser read-back; upload only with separate confirmation. No Workday Next, Save, Add or Submit clicks. |
| M16 | Multi-page run tracking and reliability checks, including expiry and closed windows; supervised end-to-end before Submit. |
| M17 | Separately authorized saved-answer matching and final checks under its approved scope. |

M12.3 introduced documentation only. M13 adds provider detection, read-only
adapter code, browser routes and a transient envelope; no database schema,
tracking state, profile aliases, framework or dependency changes.

## Milestone 13 current-page discovery (2026-11-23)

Runtime correction on 2026-11-23: the initial sandbox-started server could launch
Chromium but posting navigation failed with `ERR_NETWORK_ACCESS_DENIED`. A
network-permitted diagnostic and the restarted server's real Open route loaded
the supplied public Workday posting (200). No sign-in or field scan was performed.
Errors now distinguish browser launch from navigation and denied network access,
without echoing raw exceptions or URLs. Failed opening releases its browser.
Focused discovery/service checks passed 33 tests with 1 known warning; compilation
passed. The full-suite result below predates this error-message-only correction.

Open `/discovery-browser` in the local app (also linked from application history).
Enter an HTTPS `myworkdayjobs.com` or `greenhouse.io` posting URL and choose
**Open discovery browser**. This explicitly navigates once in a fresh headed,
non-persistent Chromium context. An existing discovery session must be closed
before another is opened; opening twice never replaces a signed-in window.

The user signs in, handles security gates and navigates manually. Choose
**Scan current page** only after credential entry is finished. This inspects
the original page reference without navigation, reload, focus, scrolling,
widget interaction or automatic retries. New tabs are not adopted. Repeated
scans reuse the same temporary session and do not persist reports or sign-in
state. Closing the window is detected on the next scan; close/restart/shutdown
discards the session. Closing while a scan is busy returns a conflict.

`app/form_discovery/current_page.py` owns provider dispatch by exact hostname
suffix boundary. Unsupported hosts fail closed. The opening hostname remains
the identity anchor: a different final host is blocked, including another
employer host. Manual path/locale changes on that host are permitted.
This is provider identification, not proof of a particular wizard step.
Gate behavior remains the accepted password/OTP/login/visible-CAPTCHA behavior;
no new live authentication or gate behavior is claimed.

Workday scanning uses the shared read-only DOM probe in explicit Workday mode.
Only associated labels/legends are used for question labels, with control-self
references, captions, aria-label answers, instruction/error descendants and
selected-item text excluded. No title or query/fragment is returned for Workday.
Native text/textarea/radio/checkbox structures can be classified for discovery;
that classification establishes no Workday mapping/fill support. Dropdown
buttons, search/selection inputs and lists, segmented dates, uploads, unobserved
native selects and custom controls remain `unsupported`; closed menus are never
opened. Selected-item displays and the observed anonymous hidden dropdown helpers
are excluded from the field list. Required evidence
retains native/ARIA/visual/unknown distinctions. Missing labels remain unknown.
An unfamiliar control can require further observation; the fixture tests do
not establish universal sanitization or cross-employer support.

The UI displays question, control, required evidence, status, options and issues;
it offers no Workday mapping, approval or execution action. Its response has
`Cache-Control: no-store`. `CurrentPageReport` wraps a provider and the existing
`DiscoveryReport`, without changing the V1 contract. Browser calls run on the
existing thread-owner worker, reused without altering execution behavior.
No candidate profile, database, credential, cookie or storage export is used.

Do not use this as a generic Review-summary export. The accepted Review DOM
gap remains; inspect only captured application steps during supervised checks.
Read-only fixture verification cannot establish live options, interactions,
uploads, authentication, session expiry or Review/submission behavior.

The implementation baseline passed 531 tests with 1 known warning in 437.74s.
The synthetic UI check covered browser open, scan and close, and its screenshot
was visually inspected. After the helper correction, 93 focused discovery tests
passed with 1 known warning in 39.74s and compilation passed. The correction
takes effect on app restart. The user reported seeing fields in the Workday scan
and accepted Milestone 13. Live behavior of custom controls remains unverified.

## Fixtures, verification and handoff

The five accepted fixtures are `application-chooser.html`, `my-information.html`,
`my-experience.html`, `application-questions.html` and `voluntary-disclosures.html`
under `tests/fixtures/workday/`. They are hand-written structural subsets with
blank controls, no saved selections, no working links, scripts or remote resources.
They are not raw live HTML or exact DOM reconstructions; counts intentionally
differ from the live captures. There is no Review fixture.

M12.2 local checks established blank/offline structures and scan completion;
the chooser yields M5 `failed` (no form controls), the four wizard fixtures
`partial`. These checks establish no live fill, upload, navigation or gate behavior.
M12.3 is documentation-only: validate links, markers and status consistency; do
not report a new application regression or live check unless one is actually run.

Raw structural captures remain ignored local evidence. Apply the existing
retention policy: evidence/screenshots/logs 30 days; successful temporary work
files deleted after processing, failed-run temporary work files after 7 days.
This SOP adds no retention job and performs no deletion. Fixtures and durable
facts must remain free of candidate values, filenames, credentials and sessions.

Update the plan, findings, progress and handoff on completion. User acceptance of
M12.2 preserves its documented gaps; it does not verify the missing behaviors.
The user accepted M12.3 and Milestone 12 overall on 2026-11-23. This acceptance
does not resolve the documented evidence gaps. The user accepted Milestone 13
on 2026-11-23. Milestone 14 requires separate authorization.
