# Application Lifecycle

## Goal and scope

This SOP defines the persisted lifecycle for one JobCopilot V1 application run. It governs safe sequencing and handoff; it did not originally authorize final submission. *Amended 2026-11-10: Milestone 9 adds the controlled submission lifecycle below; the earlier text is kept as history.*

## Preconditions

- A user provides a valid job URL.
- The system can create a local run record.
- Candidate facts, when used, are user-maintained and verified.
- Filling cannot occur until the user explicitly approves values.

## Primary states

```text
created
  -> job_analyzed
  -> browser_opened
  -> form_discovered
  -> mapped
  -> awaiting_review
  -> approved
  -> filled
  -> verified
  -> ready_for_manual_submission
  -> user_reported_submitted
```

## Terminal and handoff states

- `blocked`: a human action or unsupported portal behavior is required.
- `failed`: a technical failure prevents safe continuation.
- `cancelled`: the user stopped the run.
- `not_submitted`: the user reported that they did not submit.

## Transition rules

| From | To | Required condition |
|---|---|---|
| `created` | `job_analyzed` | Job facts were inspected and extraction outcome recorded. |
| `job_analyzed` | `browser_opened` | A controlled browser session opened the target page. |
| `browser_opened` | `form_discovered` | Supported controls were inspected and recorded. |
| `form_discovered` | `mapped` | Every discovered field received an explicit mapping status. |
| `mapped` | `awaiting_review` | Proposed values and uncertainties are available to the user. |
| `awaiting_review` | `approved` | The user explicitly approved the values eligible for filling and addressed required unknowns. |
| `approved` | `filled` | Only approved values were filled. |
| `filled` | `verified` | Live-page read-back completed and discrepancies were recorded. |
| `verified` | `ready_for_manual_submission` | Verification is complete and the user can review the prepared form. |
| `ready_for_manual_submission` | `user_reported_submitted` | The user reports manual submission. |
| any active state | `blocked` | A gate, ambiguity, unsupported flow, or uncertain portal state requires user action. |
| any active state | `failed` | A technical failure makes safe continuation impossible. |
| any active state | `cancelled` | The user stops the run. |
| `ready_for_manual_submission` | `not_submitted` | The user reports that they did not submit. |

## Validation and safety checks

- Enforce legal transitions in deterministic code and persist each meaningful transition with a timestamp and reason.
- Do not move to `filled` without explicit human approval.
- Do not move to `verified` until the browser's actual current values have been read back.
- Do not move to a submission-success state based on the absence of exceptions.
- Do not auto-retry filling or submission-like actions after timeout; inspect the page and run state first.

## Failure and handoff behavior

Move to `blocked` and explain the required action for CAPTCHA, OTP, login, account creation, passwords, ambiguous required fields, unsupported controls, multi-step flows, or unreliable browser inspection. Move to `failed` when a browser crash, network failure, or other technical fault leaves the current state uncertain. Preserve the state and evidence references needed for user review; do not guess or silently restart.

## Logging, evidence, and tests

- Log state transition, timestamp, reason, and safe evidence reference.
- Do not log credentials, secrets, or unnecessary candidate/page content.
- Tests must cover legal and illegal transitions, approval gating, blocked handoffs, technical failures, cancellation, and user-reported outcome states.

## Milestone 9 amendment — submission lifecycle (2026-11-10)

The persisted, manual-submission lifecycle above is historical and was never built as written. Controlled submission uses its
own explicit state machine (see `architecture/application-submission.md`), persisted in `application_submissions`:

```text
preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting -> submitted | submission_unknown
blocked | failed_before_submission | cancelled   (nothing was clicked)
submission_unknown -> submitted | not_submitted  (only by explicit user reconciliation)
```

Rules: `submitting` is entered only from `awaiting_final_confirmation` after the user's explicit confirmation; `submitted` needs
positive portal evidence (or the user's explicit reconciliation, recorded as `user_reconciled`); `submission_unknown` is never
retried automatically; a click is never repeated; at most one `submitting|submitted|submission_unknown` row exists per
application. `user_reported_submitted` / `not_submitted` map to the reconciliation outcomes.

## Milestone 10 amendment — persisted run lifecycle (2026-11-11)

The conceptual lifecycle at the top of this document (`created -> job_analyzed -> ... -> user_reported_submitted`) is
historical; discovery, mapping and review stayed transient by earlier user decisions, so a persisted run begins when a
verified approval opens a Milestone 8 execution. The implemented, persisted run states (`application_runs.workflow_state`,
with every transition in `application_run_events`) are:

```text
approved -> page_verification -> awaiting_fill_confirmation -> filling -> verification -> filled | partially_filled
   (any of these) -> blocked | failed | cancelled
filled -> submission_review -> awaiting_final_confirmation -> submission_confirmed -> submitted | submission_unknown
submission_review / awaiting_final_confirmation / submission_confirmed -> submission_blocked | submission_failed
submission_review / awaiting_final_confirmation -> submission_cancelled
submission_blocked | submission_cancelled -> submission_review
submission_unknown -> submitted | not_submitted      (only through Milestone 9 reconciliation)
in-flight state -> interrupted                       (restart recovery only)
interrupted -> submitted | not_submitted             (Milestone 11, 2026-11-12: only when the user reconciles the
                                                      submission_unknown row that the interruption left behind)
```

The user's report (`not_reported | reported_submitted | reported_not_submitted`) is **not** a lifecycle state: it is a
separate record with its own timestamp and note, never inferred from a technical state and never changing one. The
conceptual `user_reported_submitted` / `not_submitted` names therefore map to: `not_submitted` = the Milestone 9
reconciliation outcome (technical, user-evidenced); `reported_submitted` = the user's own report (Milestone 10). Rules:
every transition is validated against `TRANSITIONS` in deterministic code and persisted with timestamp and reason; a crash
or restart marks in-flight runs `interrupted`, never success; the Milestone 8 and 9 state machines stay authoritative for
their own steps. SOP: `architecture/application-tracking.md`.
