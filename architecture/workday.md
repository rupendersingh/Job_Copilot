# Workday current-page workflow

## Scope and preconditions

The user supplies an HTTPS employer posting and signs in/navigates manually in a temporary headed browser. One captured page is reviewed and filled at a time. Production code never clicks Next, Save, Add or Submit. Only exact implemented widget shapes are eligible; [BLAST sections 16–17](../BLAST.md) govern evidence and safety. Milestone status is maintained only in [task_plan.md](../task_plan.md).

## Capabilities and evidence

| Capability | Implemented boundary | Recorded live evidence | Remaining limits |
|---|---|---|---|
| Current-page scan/review | My Information, Application Questions, captured Voluntary Disclosures; My Experience resume-only | Four reviews recorded in one Mavenir run | Other employers, Self-Identify and Review DOM unverified |
| Text filling | Approved compatible text/email/tel/url/textarea; preserve existing values | One approved attempt preserved seven values; zero verified writes | Successful new writes unverified in that session |
| Phone Device Type | Exact observed `workday-phone-type` linked-listbox widget | Explicitly requested selection and caption/menu behavior checked through MCP | No other dropdown inherits this evidence; not proof of an end-to-end app fill |
| Full date | `workday-full-date`; month/day/year on non-repeatable question pages; ISO approval | Existing date structure, validity and read-back observed; no overwrite | New date write fixture-verified only; policy threshold D1 unresolved |
| Resume | `workday-resume`; My Experience only; exact previewed file and separate confirmation | Existing successful attachment markers observed; attachment preserved | New upload fixture-verified only; policy threshold D1 unresolved |
| Session tracking | Separate SQLite run/page-event records and manual report | Four reviews in one run; restart marked prior run interrupted | Manual report, live timeout and journey through Review unverified live |

Implementation is not acceptance or proof of live writes. The standing live-verification requirement and unresolved interpretation are recorded as D1 in [findings](../findings.md#open-decisions-and-evidence-gaps). This SOP documents existing code without authorizing new live actions or expanding support.

## Milestone 13 current-page discovery (2026-11-23)

Open `/discovery-browser` and explicitly open one HTTPS `myworkdayjobs.com` or `greenhouse.io` posting. Opening navigates once in a fresh non-persistent context; an existing session must be closed before another is opened. The user handles sign-in and all page transitions. Scan reuses the original page reference; new tabs are not adopted. Close/restart/shutdown discards sign-in and reviews. Closing while scanning is busy is refused.

Provider dispatch uses exact hostname suffix boundaries. The opening hostname anchors identity; another host is blocked, while manual path/locale changes on the same host are permitted. Fixed visible markers, not URL alone, identify captured steps. Password/OTP/login/visible-CAPTCHA gates remain active; invisible CAPTCHA is warning-only, not proof of absence.

Question labels come from associated labels/legends, excluding selected captions, control-self references, instruction/error descendants and selected-item text. Hidden helper inputs and selected-item displays are not standalone questions. Preserve native/ARIA/visual/unknown required evidence. Workday reports omit title and query/fragment; scanning is transient and uses `Cache-Control: no-store`. Tracking persists only separate fixed events/counts.

## Milestone 14 mapping and page review

`POST /discovery-browser/review` scans the same browser and starts the shared review service. Exactly one supported visible step marker and usable discovery are required. My Experience allows only the resume; repeated employment/education/language fields are unsupported. Unknown steps, Self-Identify, chooser, Review summaries and blocked/failed scans refuse review. Generic `POST /reviews` cannot create an unbound Workday review.

Exact observed aliases map explicit first/last names, email, phone, city and supplied optional address/postal fields; names are not split and missing facts are not inferred. Exact saved answers remain proposals. The credential rule stays active; dormant question categories do not create a blanket Voluntary Disclosures exclusion. Forbidden mapping sources remain forbidden.

The signed snapshot binds provider, safe opening/final URLs, step, discovery status/issues and field structure/classification, excluding scan IDs/times and current values. A browser revision and read-only callback revalidate each view/decision/completion/verification. Changed page, gate, structure, window, scan or review invalidates decisions and approval. The shared profile/rules checks, HMAC, one-live-review rule, 60-minute expiry and wipe lifecycle remain. A change reversed between checks is unobserved. Greenhouse execution refuses a Workday artifact.

## Approved filling and upload

1. Start a fresh current-page review, decide each eligible proposal and complete it. Standalone Scan is optional diagnostics and invalidates an earlier review.
2. For a resume, `POST /discovery-browser/upload-preview` accepts only the completed `review_id` and shows a no-store filename/destination preview. The preview is bound to the review and exact resolved file.
3. `POST /discovery-browser/fill` accepts `review_id`, `confirm_fill=yes` and optionally `confirm_upload=yes`; it accepts no client selector/path/value. Cross-origin requests are refused.
4. `DiscoveryBrowserService.fill_review` obtains review lock before browser lock, consumes one attempt and dispatches `workday_fill.fill_text_fields` on the browser-owning worker. The worker never calls back into the review service. Existing page state is used without reopening the URL.
5. Check provider/step/URL/gates/structure/revision/expiry, locator uniqueness/visibility and compatibility before writes. Preserve populated values and recheck timeout/expiry immediately before writing. Read back immediately and again in a final pass. Stop remaining writes on uncertainty or mismatch; timeout/failure still consumes the attempt.
6. Inspect results and manual fields before navigating yourself. Results contain labels/status/reason/counts, not approved/actual values. `verified` describes attempted approved writes, not application completion.

### Scoped widget rules

Phone Device Type's exact button opens a linked listbox. Compare live options with reviewed options before selecting; preserve non-placeholder captions and wait for asynchronous menu closure before read-back. Only the observed phone button/option clicks are permitted in the adapter. Country, phone-code and other custom dropdown/search controls do not inherit this permission.

Full-date groups are one ISO YYYY-MM-DD approval. Preserve any populated segment; verify all segments and calendar validity. An invalid widget/container or visible validation error prevents success even when values match. Return only `portal_validation_error`, never portal error text. Calendar buttons, partial dates and repeated-section dates stay manual.

Resume upload requires safe in-root resolution of the approved profile reference, previewed filename, unchanged bytes and preserved accept restrictions. Existing attachment items prevent overwrite even when the native file input is empty. Success requires one item with the exact approved filename and visible success marker: `file-upload-item`, `file-upload-item-name`, `file-upload-successful`. Filename text alone is insufficient. The observed `delete-file` marker is evidence only, not permission to delete.

## M16 run tracking

One successful Workday browser opening creates one run anchored to the posting. Manual navigation keeps the run; revisits append reviews rather than overwriting them. Browser hooks record inspection, review, fill and closure events with fixed page markers, opaque review IDs, timestamps and counts. They never persist labels, answers, filenames, page HTML, credentials or sign-in state.

Persistence is `WorkdayTracking` in `app/application_tracking/repository.py`; event models are in `workday.py`, HTML routes in `workday_routes.py`. Active runs become interrupted at startup without restoration. Inspection/session failures close the run as session_lost; gates record blocked inspections. Fill exceptions record uncertainty. Tracking failures show a fixed error banner and do not authorize another attempt. See [contracts](data-contracts.md#workday-tracking-contracts-m16), [lifecycle](application-lifecycle.md#workday-session-lifecycle) and [tracking routes](application-tracking.md#workday-session-tracking-m16).

## Reconnaissance, fixtures and privacy

The [accepted M12 facts](../tests/fixtures/workday/README.md) describe five hand-written blank/offline fixtures from one employer. They are structural subsets, not raw live DOM or evidence of working writes. Generic scanner support counts are not Workday interaction support counts. No Review fixture exists.

For separately authorized live checks, use a fresh readiness signal after manual sign-in, inspect only the agreed step, and keep credentials/answer summaries out of output. Do not use generic Review-summary capture. The historical `promptAriaInstruction` leak demonstrates that structural attributes may contain answers; exclude instruction/error text and selected captions. Synthetic leak checks are not universal sanitization. Never persist browser cookies/storage/authentication state, bypass network controls, or terminate a user-controlled session for a documentation task.

Initial reconnaissance scripts and stale process IDs are historical; [archived procedure](../docs/archive/2026-11-29-before-cleanup/architecture/workday.md#supervised-read-only-reconnaissance-procedure) is not a current session instruction. Development evidence follows the [retention policy](../BLAST.md#10-global-invariants-and-privacy); no cleanup runs automatically.

## Verification and handoff

Relevant fixtures/tests cover discovery helpers, page binding, approval expiry/consumption, no overwrite, scoped widget checks, attachment preview, uncertainty, tracking and restart. `tests/test_workday_static_safety.py` permits narrowly scoped adapter actions while forbidding production Next/Save/Add/Submit and scripted navigation; it is a source guard, not formal verification or a sandbox.

Exact historical commands/results and live limits are in [progress](../progress.md). M16 full regression recorded one failure before the persistence relocation; affected focused checks passed afterward, with no post-fix full run recorded. Current browser state is not established by this documentation. No new scan, fill, upload, navigation or submission occurred during cleanup.
