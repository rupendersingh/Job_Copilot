# Browser lifecycle SOP

**M15 current update (2026-11-26, in progress):** the current-page browser now
supports approved text filling after completed signed Workday review and explicit
confirmation through `POST /discovery-browser/fill`. It uses the same temporary
page, never navigates after opening the posting, preserves existing values and
requires immediate/final read-back. Each review allows one attempt. Dropdowns,
dates and uploads remain unsupported. Read-only Scan/Review behavior is unchanged;
Review already scans/maps so a separate Scan is unnecessary. This supersedes
historical no-fill statements below. See [current Workday SOP](workday.md).

M13 (2026-11-23) adds a separate headed current-page discovery session at
`/discovery-browser`; see [Workday SOP](workday.md#milestone-13-current-page-discovery-2026-11-23).
Initial Open navigates once; Scan never navigates. Manual sign-in only. Existing
Greenhouse URL discovery and the APIs below retain their behavior.

M14 (authorized 2026-11-25) adds `POST /discovery-browser/review`: a new read-only
scan of a captured Workday step starts the shared signed review flow. Fixed visible
page markers identify the supported steps; snapshots also bind page structure and
safe URLs. Review operations recheck the page through this browser's worker;
explicit rescan/close or changed/closed/gated pages invalidate the earlier review.
No Workday fill or navigation action is added. See the M14 section of the Workday SOP.

## Goal and scope

`app/browser/browser_session.py` launches a temporary Playwright Chromium
browser. It can do two things with a supplied page:

- `open_page(url)` (Milestone 2) returns the page's title and final URL.
- `read_page_html(url)` (Milestone 3) returns the transient rendered HTML for
  the job-intelligence page reader.

- `inspect_page(url, inspector)` (Milestone 5) runs a read-only inspector on a
  temporary page; see "Page inspection" below.

Field interaction, browser persistence, and submission are out of scope.
Form discovery is specified in the Greenhouse form discovery SOP below.

## Preconditions

- Python dependencies from `requirements.txt` are installed.
- Chromium is installed with `python -m playwright install chromium`.
- The caller supplies a URL and handles any typed browser error as a failed or
  blocked workflow state.

## Input and output

- Input: a URL string.
- `open_page` output: `PageDetails(title, url)` after `domcontentloaded`.
- `read_page_html` output: the page's rendered HTML string after
  `domcontentloaded`. The caller holds it in memory only; it is never persisted.
- Errors: `BrowserLaunchError`, `BrowserNavigationError`, or
  `BrowserShutdownError`, all derived from `BrowserSessionError`. Calling either
  method before the session is started raises `BrowserSessionError`.

## Processing and safety checks

1. On entering the context manager, start Playwright, launch headless
   Chromium, and create one temporary, non-persistent context. A failure
   releases any partially started resources and raises `BrowserLaunchError`.
2. For each call, create a page in that context and apply the navigation
   timeout (default 10 seconds).
3. Navigate to the supplied URL.
   - `open_page` returns the title and final URL. The page stays open until the
     context closes.
   - `read_page_html` returns `page.content()` and always closes the page,
     whether or not the read succeeded.
4. On navigation failure, close the page and raise `BrowserNavigationError`
   instead of returning a success result.
5. On context exit, close the context, browser, and Playwright runtime.
   A shutdown failure raises `BrowserShutdownError`, unless another exception
   is already propagating; in that case the original exception wins.

The component never creates a persistent profile or stores cookies,
credentials, page contents, screenshots, or evidence.

## Failure, retry, and handoff

Launch, navigation, and shutdown failures are surfaced to the caller. This
module does not retry automatically: a caller must first inspect the run state
before deciding whether a retry is safe. `JobPageReader` translates
`BrowserNavigationError` into `JobPageReadError`, and the API returns HTTP 502.

## Tests and acceptance criteria

- A local `data:` test page verifies Chromium launch, navigation, title, and
  URL capture without depending on an external network.
- A local `data:` HTML page verifies `read_page_html` returns rendered content.
- An invalid URL verifies that navigation errors are explicit.
- A public-page smoke check may be run manually when network access is
  available; its result must not be claimed when DNS or network access fails.
  *History:* until 2026-11-08 the Playwright runtime was denied external access
  (`ERR_NETWORK_ACCESS_DENIED`). Since 2026-11-09 Playwright has opened the
  agreed Greenhouse pages repeatedly (supervised discovery, fill and
  non-submitting live checks; last on 2026-11-12 during the Milestone 11
  end-to-end validation).

## Milestone 11 reliability notes (2026-11-12)

- `BrowserShutdownError` is raised when a resource refuses to close; the
  remaining resources are still released and the error is typed (tested).
- A navigation that never completes ends as `BrowserNavigationError` after the
  session's timeout (default 10 s; the discovery CLI uses 30 s); the page is
  closed and the caller reports `failed`, never success.
- A hard termination of the Python process (no `atexit`) takes Chromium down
  with it: Playwright's driver exits when its pipe closes (verified with a
  killed child process; 4 Playwright processes before, 0 afterwards).

## Page inspection (Milestone 5)

`BrowserSession.inspect_page(url, inspector)` navigates one temporary page,
runs a caller-supplied read-only `inspector(page)`, and always closes the page,
whether navigation, inspection, or neither failed. Navigation failure raises
`BrowserNavigationError`. Inspector exceptions propagate unchanged after the
page is closed. No other browser lifecycle behavior changed.

# Greenhouse form discovery SOP (Milestone 5)

## Goal and scope

Given one user-supplied Greenhouse application URL, open the page through the
existing `BrowserSession`, inspect the rendered DOM **read-only**, and return a
structured, **transient** discovery report. The report covers controls, labels,
control types, required state, accessible options, visibility, disabled state,
and uncertainty.

Out of scope: filling, focusing, clicking, or uploading; opening dropdowns;
candidate-profile access; field mapping; LLM interpretation; submission;
persistence of any discovery result; and multi-page wizards.

## Preconditions

- The browser lifecycle preconditions above are met.
- The URL is an absolute HTTP(S) URL whose host is `greenhouse.io` or a
  subdomain of it. The API and command-line entry points enforce this. The
  service layer itself accepts local `data:` pages for deterministic tests.
- Only one discovery runs at a time. A concurrent request is refused, never queued.

## Module layout (`app/form_discovery/`)

| Module | Responsibility |
|---|---|
| `models.py` | Pydantic contracts: raw page scan (browser output) and discovery report (public output). |
| `dom_scan.py` | Browser page access: one read-only `page.evaluate` that returns raw control evidence. |
| `builder.py` | Deterministic, pure-Python interpretation: gates, labels, required state, grouping, duplicates, statuses, summary. |
| `service.py` | Orchestration: one-at-a-time lock, temporary `BrowserSession`, error-to-report translation. Holds no results. |
| `__main__.py` | Supervised command-line trigger that prints one report as JSON to stdout. |

`POST /form-discoveries` in `app/main.py` is the API trigger.

## Processing steps

1. Validate the URL; generate `discovery_<uuid4 hex>`.
2. Acquire the single-discovery lock or refuse (`DiscoveryInProgressError`, HTTP 409).
3. Open a temporary `BrowserSession` and call `inspect_page` with the DOM scan.
4. After the `load` event the scan waits at most `PRE_SCAN_WAIT_MS` (2,000 ms,
   a hard cap; callers can only shorten it) with Playwright's passive timer, so
   late widgets and CAPTCHA indicators can render. The wait never clicks,
   focuses, types, scrolls, or submits. Browser cleanup and error handling are
   unchanged: `inspect_page` still always closes the page.
   Then the DOM scan runs one script and **never** reads `.value`, `.checked`, or
   `.files` of a form control. It never dispatches events, focuses, clicks,
   types, or submits. It returns only:
   - Each native `input`, `select`, `textarea`, and `button` in DOM order, with
     its tag, type, role, `name`, `id`, form index, label candidates and their
     sources, group-label candidates (radio, checkbox, and file inputs),
     `required`, `aria-required`, `autocomplete`, whether an ancestor has
     `aria-hidden="true"`, `tabindex`, visibility, disabled state, `multiple`, `accept`, and
     select option labels (an option's value is used only to flag an empty
     placeholder, never returned).
   - Custom ARIA or `contenteditable` controls that are not native elements.
   - Page facts: title, final URL, form count, CAPTCHA indicators classified
     as visible or invisible (iframe URLs are not returned), and a count of
     other iframes.
5. The builder checks access gates first. Any gate produces a `blocked` report
   with **no fields**. Gates are:
   - A visible CAPTCHA challenge or widget (reCAPTCHA, hCaptcha, Turnstile).
   - A password input.
   - A one-time-code input (`autocomplete="one-time-code"`, or an `otp`/`one-time`/`verification_code` name or id).
   - A login-like final URL path (`login`, `sign_in`, `signin`, `sign-in`, `auth`).
   - A final host different from the requested host (unexpected redirect).
6. If no gate fires, the builder groups radios by form and `name`. Checkboxes
   that share a `name` become one `checkbox_group`; other controls become one
   field each, numbered `field_<discovery_id>_<n>` in DOM order from 1.
7. Labels are chosen in accessible-name order:
   `aria_labelledby` → `aria_label` → `label_for` → `label_wrap` →
   `fieldset_legend` → `content` (button caption) → `title` → `placeholder`.
   Radio and checkbox groups use `fieldset_legend` or the group's
   `aria-labelledby`/`aria-label`. A file input uses its enclosing group's
   label when one exists. Greenhouse labels the file input itself "Attach" and
   puts the question ("Resume/CV") on a `role="group"` wrapper. Leading and
   trailing `*` markers are removed from the label text and recorded as a visual marker.
8. Required state, in order:
   - `required`: native `required`, or `aria-required="true"` (on the control or radio group).
   - `optional`: `aria-required="false"`, or the label explicitly says "optional".
   - `visually_indicated`: only an asterisk marker exists. This is not treated as required.
   - `unknown`: no evidence.
9. Field discovery status means "was this control identified reliably",
   **not** "can V1 fill it":
   - `unsupported`: a control type outside the V1 set, a custom ARIA or
     `contenteditable` control, or a combobox whose options are not in the DOM.
   - `informational`: hidden inputs, buttons, and page helpers. They are
     reported for completeness and never filled or activated. Page helpers are:
     - CAPTCHA response fields (`g-recaptcha-response`, `h-captcha-response`,
       `cf-turnstile-response`), flagged `captcha_response_field`.
     - Controls that are inside `aria-hidden="true"` and have `tabindex="-1"`,
       flagged `aria_hidden_helper`. Example: the `required` validation input
       a custom dropdown library places beside its combobox.
   - `ambiguous`: missing label, placeholder-only label, duplicate label,
     not visible, disabled, an unnamed radio, a select without options, or
     duplicate option labels.
   - `restricted`: a credential-like field (see "Credential-like fields" below).
   - `supported`: otherwise.
10. The report status is `blocked` for any blocking issue, `failed` for any
    error, `partial` for any warning or field issue, and `complete` otherwise.
    A browser or navigation failure returns a `failed` report. All browser
    resources are released before the report is returned.
11. The report is returned to the caller and then discarded. Nothing is
    written to SQLite or the file system, and nothing is logged.

## Supported control set

| Control | Fields reported |
|---|---|
| text, email, tel, url inputs | label, label source, required state |
| textarea | label, label source, required state |
| select (native) | label, required state, option labels (placeholder and disabled flagged), multiple |
| checkbox / checkbox_group | label or group label, member option labels, required state |
| radio_group | group label, option labels, required state |
| file input | label, required state, `accept` (never uploaded) |
| hidden input | name/id only; value never read (`informational`) |
| button / submit / reset / image input | accessible label and type; never activated (`informational`) |

Everything else (for example date, number, search, range, color, comboboxes,
and custom ARIA widgets) is reported as `unsupported`.

## Security and human control

- Read-only inspection with one `evaluate` call. No candidate data module is
  imported by `app/form_discovery/`.
- No control values, hidden-input values, cookies, tokens, iframe URLs, raw
  HTML, DOM snapshots, or screenshots enter the report or any store.
- Gates stop the discovery and are reported; they are never solved, bypassed,
  or retried automatically.

## Failure, retry, and handoff

- `blocked`: the user must resolve the gate manually. Discovery is not retried automatically.
- `failed`: launch, navigation, or inspection failure. The underlying error
  class and message are reported, and the user decides whether to retry.
- Invisible CAPTCHA (a badge or a `size=invisible` widget without a visible
  challenge) is a **warning** (`captcha_present_invisible`), not a gate,
  because it does not prevent read-only inspection. Approved by the user on
  2026-11-09.

## Credential-like fields (added 2026-11-09)

A text input whose label evidence, `name`, or `id` contains `password`,
`passcode`, or `passphrase` (case-insensitive substring, any label candidate) is
marked `sensitive: true`, gets the issue `credential_field`, and has status
`restricted`. The rule fails closed and may over-match; a match stays visible
rather than being hidden. Informational helpers are never marked.

- This is separate from the `password_field` gate, which blocks on
  `type="password"`.
- The field's value is never read (the scan never reads values).
- Milestone 6 must not map it to any candidate path, and Milestone 7 must
  never fill it. Neither milestone may treat `restricted` as `supported`.
- Example: "Website Password (if applicable)" on the VML/WPP page.

## CAPTCHA representation and detection timing

- A visible challenge or widget: `captcha_challenge`, severity `blocking`,
  status `blocked`, no fields.
- Invisible reCAPTCHA (an invisible iframe or `.grecaptcha-badge`):
  `captcha_present_invisible`, severity `warning`. Its response textarea is an
  `informational` `captcha_response_field`. Nothing is clicked, focused, or solved.
- Detection depends on the CAPTCHA iframe or badge being in the DOM when the
  scan runs. Before the 2026-11-09 decision the scan waited only for `load`:
  the primary URL showed the invisible-CAPTCHA warning in two earlier runs and
  none in three later runs. The approved 2-second pre-scan wait fixed this on
  both live pages (both now report `captcha_present_invisible`). Detection is
  still **timing-dependent**: a CAPTCHA that renders later than the wait is
  missed, so a report with no CAPTCHA issue never proves the page has no CAPTCHA.

## Known limitations

- Greenhouse's custom dropdowns (comboboxes) do not expose options without
  interaction, so they are `unsupported` with `options_not_accessible`. Options
  are deliberately **not** discovered: that needs interaction and requires
  separate authorization in a future milestone. On the primary test page this
  affects six comboboxes; on the secondary page, nine.
- Only the main frame is inspected. Iframes other than CAPTCHA are counted, not inspected.
- Multi-page wizards and content revealed by interaction are not discovered.
- A text field whose label mentions a password (for example "Website
  Password (if applicable)") is not a password-type input and is not a gate. It
  is `restricted` and must never be mapped or filled.
- A lone checkbox can carry only the label "Yes" (secondary page, field 38); the
  question text is outside the control's label evidence. Mapping must treat it as
  needing human review.

## Tests and acceptance criteria

- Synthetic HTML fixtures, loaded as local `data:` pages in real Chromium,
  cover every control type in the supported set; required, optional,
  visually-indicated, and unknown states; missing and duplicate labels; hidden
  and disabled controls; unsupported and custom controls; malformed markup;
  every gate type; ID uniqueness; transience; read-only behavior; and resource
  cleanup.
- Live discovery on the agreed Greenhouse pages must be **user-supervised**
  (`python -m app.form_discovery <url> --headed`). A system-Chrome page load does not count.
  Results are recorded per page in `findings.md`. **Latest** (with the
  2-second wait, agent run, headed, 2026-11-09):
  - Primary (VML/WPP): 41 controls: 11 supported, 0 ambiguous, 8 unsupported,
    21 informational, 1 restricted; warnings `captcha_present_invisible` and
    `iframes_not_inspected`.
  - Secondary (Guidepoint): 48 controls: 13 supported, 0 ambiguous, 11
    unsupported (8 comboboxes, 2 date-year inputs, 1 hidden phone-country
    listbox), 24 informational; the same two warnings.

  User-accepted supervised figures **before** the wait (history): primary 37
  controls (12 supported, now 11 + 1 restricted, 6 unsupported, 19
  informational); secondary 44 controls (13 / 0 / 9 / 22, no page issues).
- Wait tests: `test_pre_scan_wait_is_capped_at_two_seconds_and_precedes_the_scan`,
  `test_pre_scan_wait_can_be_shortened_but_never_lengthened`,
  `test_pre_scan_wait_can_be_skipped`,
  `test_wait_lets_a_late_invisible_captcha_surface_as_a_warning`,
  `test_wait_lets_a_late_visible_captcha_block_discovery`,
  `test_pre_scan_wait_is_bounded_and_does_not_interact`, and
  `test_comboboxes_and_date_year_inputs_stay_unsupported`. Static fixture tests
  pass `wait_ms=0` to stay fast.
- Regression tests for the credential rule:
  `test_password_labelled_text_field_is_sensitive_and_restricted`,
  `test_credential_field_value_is_never_read_or_reported`,
  `test_credential_detection_is_deterministic_and_fails_closed`, and
  `test_ordinary_fields_and_helpers_are_not_marked_sensitive`.
