# Application Tracking SOP (Milestone 10 — Application Tracking)

## Authorization and scope

Authorized by the user on 2026-11-11 after the acceptance of Milestones 1–9, as the "Application Tracking" item of the
original plan. Numbering (recorded in `BLAST.md` §14): **Milestone 10 = Application Tracking**, **Milestone 11 =
Reliability and V1 Acceptance (not authorized)**. The four deliverables are M10.1 persisted runs and transitions, M10.2 a
local history screen, M10.3 user-reported outcomes kept apart from technical verification, and M10.4 review of failed,
blocked, cancelled and interrupted runs.

Out of scope and not built: automatic retries, resubmission, workflow restart, background execution, scheduled jobs,
notifications, analytics, bulk handling, new ATS providers, LLM features, new frameworks. Tracking **observes**; it never
drives a workflow, never touches a browser and never writes the Milestone 9 table.

## Goal

Keep an auditable local record of every application run (one Milestone 8 execution started from a verified approval, plus
the Milestone 9 submission reviews made from it), survive restarts, and show it on a plain server-rendered history screen
where the user can also record their own outcome report.

## Module layout (`app/application_tracking/`)

| Module | Responsibility |
|---|---|
| `models.py` | Run states (`RunState`), legal `TRANSITIONS`, `IN_FLIGHT_STATES`, `TERMINAL_STATES`, `REVIEWABLE_OUTCOMES`; persisted `RunRecord` and `RunEvent`; views `RunSummary`, `RunDetail`, `TechnicalSubmission`, `HistoryView`; input `UserReportRequest`. |
| `repository.py` | SQLite tables `application_runs` and `application_run_events`; idempotent `initialize()` with restart recovery; atomic `transition`; `record_user_report`; reads. The only module that imports `sqlite3`. |
| `service.py` | `ApplicationTrackingService`: hook methods called by Milestones 8 and 9, the history and detail views, the user report. Hooks never raise into the workflow. |
| `routes.py` | `GET /applications`, `GET /applications/{run_id}`, `POST /applications/{run_id}/report`; JSON or Jinja2 plain forms (`app/templates/application_tracking/`). No HTMX. |

Changes to accepted code (minimal, notification only):

* `ApplicationExecutionService(..., tracker=None)`: calls `execution_started` when an operation is created (before the first
  transition) and `execution_state` inside `_transition` (which now accepts the reason codes that `_finish` already had).
  `ExecutionView.run_id` names the run. A tracker error is swallowed by `_track`; the fill is never changed.
* `ApplicationSubmissionService(..., tracker=None)`: calls `submission_started` after the outcome row is inserted in
  `prepare`, and `submission_state` inside `_transition` (reasons passed explicitly at the terminal call sites, including
  `user_reconciled` for reconciliation). No gate, claim, click, evidence or persistence behaviour changed; the static
  Milestone 9 tests (single click, no logging/network/files/threads, `sqlite3` only in its repository) still hold.
* `SubmissionRepository.list_all()` (read only) and `JobRepository.find_by_application_url()` (read only).
* `app/main.py`: `tracking_repository`, `application_tracking_service`, the router, and `tracking_repository.initialize()`
  in the existing lifespan after the submission repository. Importing the module creates nothing.
* The review and filling base templates gained a link to `/applications`; `review.css` gained table and status styles.

## Data model

**One run = one execution.** A run is created when Milestone 8 opens an execution from a verified approval, so it carries the
`review_id`, `discovery_id`, `execution_id`, the application URL without query, the `application_key` (SHA-256 of host +
path, identical to Milestone 9's), company and job title derived deterministically from the reviewed page title
("Job Application for X at Y"; otherwise `null`, never guessed), a `job_id` when **exactly one** job record has the same host
and path, and `previous_run_id` (the most recent earlier run of the same application; BLAST.md §8.3). The latest
`submission_id` is stored as a reference; every submission id also appears on its events.

**Technical state** (JobCopilot's evidence) = the run's `workflow_state` plus the Milestone 9 row read by `submission_id` at
view time. The submission row is never copied into the run, so `application_submissions` stays the single source of truth
for the technical submission outcome. **User report** = `user_report_status` (`not_reported | reported_submitted |
reported_not_submitted`), `user_report_note` (at most 500 printable characters) and `user_reported_at`. The two are stored
in different columns, written by different statements, and shown in separate sections.

**Events** (`application_run_events`, append-only, per-run `sequence`): kind `transition` (`from_state`, `to_state`,
`reason`, `reference` = execution or submission id) or `user_report` (`reason` = the status, `note`).

## Run states and transitions

```text
approved -> page_verification -> awaiting_fill_confirmation -> filling -> verification -> filled | partially_filled
   (any of these) -> blocked | failed | cancelled                                      (Milestone 8 outcomes)
filled -> submission_review -> awaiting_final_confirmation -> submission_confirmed -> submitted | submission_unknown
submission_review / awaiting_final_confirmation / submission_confirmed -> submission_blocked | submission_failed
submission_review / awaiting_final_confirmation -> submission_cancelled
submission_blocked -> submission_review          (the user handled the gate; a new review was prepared)
submission_cancelled -> submission_review        (superseded while the window stayed open)
submission_unknown -> submitted | not_submitted  (only when Milestone 9 reconciliation reports it)
in-flight state -> interrupted                   (restart recovery only)
interrupted -> submitted | not_submitted         (Milestone 11: only when the user reconciles the
                                                  submission_unknown row the interruption left behind)
```

Mapping from the implemented workflows: Milestone 8 `approval_check`→run start (`approved`), `preview_pending`→not recorded
(instantaneous), `awaiting_execution_confirmation`→`awaiting_fill_confirmation`, `completed`→`filled`, `partial`→
`partially_filled`, the rest by name. Milestone 9 `preparing`→`submission_review`, `ready_for_submission`→not recorded,
`submitting`→`submission_confirmed`, `blocked`→`submission_blocked`, `failed_before_submission`→`submission_failed`,
`cancelled`→`submission_cancelled`, the rest by name. A stage reported twice (for example a sub-step) is not duplicated.

Reasons: the workflow's own codes joined with commas (`captcha_challenge`, `approved_value_changed`, `superseded`,
`process_restart`, ...); when the workflow gives none, a stable default: `user_cancelled`, `fill_failed`, `fill_incomplete`,
`all_attempted_verified`, `portal_evidence`, `final_review_prepared`, `user_reconciled`, `approval_verified`.

Terminal for the run: `partially_filled`, `blocked`, `failed`, `cancelled`, `submitted`, `not_submitted`,
`submission_failed`. `filled` is a resting state (the window is open for the user), not terminal. `interrupted` is
final for the detail page unless the interrupted attempt left a `submission_unknown` row (then the user's Milestone 9
reconciliation still moves the run; Milestone 11).
`submission_unknown` leaves only through Milestone 9 reconciliation. Illegal transitions raise `IllegalRunTransition` and
nothing is written; the Milestone 8 and 9 state machines are unchanged and remain authoritative for their own steps.

## Restart recovery

`TrackingRepository.initialize()` (lifespan only) creates the schema if missing, then marks every run in an in-flight
state (`approved`, `page_verification`, `awaiting_fill_confirmation`, `filling`, `verification`, `submission_review`,
`awaiting_final_confirmation`, `submission_confirmed`) as `interrupted` with reason `process_restart`, because the browser
that owned it is gone. It never decides a submission outcome: Milestone 9's own recovery turns a claimed `submitting` row into
`submission_unknown` and unclaimed rows into `cancelled`, and the history reads that row. Resting (`filled`,
`partially_filled`) and terminal runs are untouched. No backfill: a Milestone 9 row without a run is listed on the history
screen as stored ("submission records without a tracked run"); nothing is reconstructed from jobs or partial records.

## Hooks never change the workflow

Each hook catches every exception, stores a one-line `last_error` (time, step, execution id, exception type and message,
never values) and returns. `_track` in Milestones 8 and 9 is a second guard. The history page shows `last_error` in a red
banner so an incomplete history is never silent. Rationale: an audit-trail failure (for example a locked SQLite file) must
not abort a fill whose browser state the user is supervising, and must never influence a submission decision.

## Routes and screens

| Route | Purpose |
|---|---|
| `GET /applications` | History: company, job title, URL (no query), started, last updated, workflow state with last reason, technical submission state (from the Milestone 9 row; "no submission attempt"; "submission record unavailable"), the user's report with its time; untracked submission rows; tracking error banner; empty state. JSON with `Accept: application/json`. |
| `GET /applications/{run_id}` | Detail: technical state section (workflow state, last reason, technical submission with evidence/reason/attempt time and whether the outcome is known, browser window open in this process), the user's report section and plain form, references (job record link, review, discovery, execution, submission, previous run), timeline. 404 for an unknown run. |
| `POST /applications/{run_id}/report` | The user's report: `status` and optional `note`. Form (303 redirect) or JSON. 422 invalid, 404 unknown, 403 cross-origin. Never changes a technical state. |

Rules shown on the screens and enforced in code: a user report is the user's statement, not portal verification; a technical
result never fills in the report; `submission_unknown` stays unknown until reconciled in the submission screen; no
candidate values, form values, paths, credentials or page content appear anywhere.

## Privacy and retention

Persisted: identifiers, application URL without query, application key, company, job title, states, reason codes,
timestamps, the user's own note. Never: form values, candidate data, passwords, cookies, sessions, OTPs, HTML, screenshots,
logs. No automatic deletion (application history is retained until the user deletes it; unchanged policy).

## Tests (`tests/test_application_tracking.py`, 29 cases)

Persistence (create/retrieve, ordered transitions with timestamps and reasons, reinitialization, foreign keys and invalid
references, duplicates, atomic rollback, idempotent initialization not at import, restart recovery, explicit state machine,
illegal transitions); the journey through the hooks (full run to `submitted`, blocked/failed/cancelled/incomplete reasons,
superseded review, hook failures visible, job and previous-run links); user reports (submitted, not submitted, invalid
statuses and notes, report never changes technical state, technical updates never overwrite a report, `submission_unknown`
stays unknown until Milestone 9 reconciliation); UI (history columns, detail timeline and form, failed/blocked/cancelled/
interrupted/unknown records, empty and unavailable states, no sensitive data, static package guarantees); integration with
real Chromium (a real synthetic fill and one-shot submission tracked end to end, blocked and cancelled fills and restart
interruption, a broken tracking store never changing the fill or the submission). The Milestone 8 helper `make_env` gained a
pass-through `tracker` argument and the Milestone 9 lifespan test now isolates the tracking repository from `data/`; no
existing assertion was weakened.

## Milestone 11 changes (2026-11-12)

* `TRANSITIONS["interrupted"] = {"submitted", "not_submitted"}` and `interrupted` left `TERMINAL_STATES`: the Milestone 9
  reconciliation of a persisted `submission_unknown` row (now possible after a restart; see
  `architecture/application-submission.md`) is recorded on the interrupted run with reason `user_reconciled` instead of
  surfacing as a tracking error. `interrupted` is still reachable only through restart recovery.
* `RunDetail.terminal` is computed: a run is final when its state is terminal, or when it is `interrupted` and no
  `submission_unknown` row awaits reconciliation.
* The history and detail pages link an unknown technical outcome to `/submissions/{submission_id}`.
* `browser_open` on the detail page now comes from the Milestone 8 liveness probe, so a window the user closed is shown
  as closed.

## Known limitations

* The history records runs from the moment a verified approval opens an execution; discovery, mapping and review remain
  transient by earlier user decisions and are referenced by id only.
* After a restart, a `filled` or `partially_filled` run keeps that last known state; the detail page says no browser window
  is open. The user can still record a report. *(Superseded 2026-11-12:)* an unknown outcome from a previous process
  **can** now be reconciled through `/submissions/{id}` (linked from the history); the earlier limitation that this
  needed the in-memory view no longer applies.
* Company and job title come from the Greenhouse page title pattern; other title shapes give "not identified".
* Reasons are stable codes, not prose; the timeline shows them verbatim.
* The screens were checked in headless Chromium on Windows at 1280px and 390px (light theme) with synthetic data served by
  the real application; no live Greenhouse run was performed for this milestone (none is required: tracking observes).
