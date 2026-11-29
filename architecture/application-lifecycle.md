# Application Lifecycle

## Scope

Greenhouse workflow states and Workday session states are separate. Candidate facts must be verified, approval must be current, and an attempted action is not proof of success. Original conceptual states that were never built are retained only in the [archive](../docs/archive/2026-11-29-before-cleanup/architecture/application-lifecycle.md).

## Greenhouse persisted run

A run begins when a verified review opens an execution. Discovery, mapping and review remain transient. The run table and event log follow these implemented transitions:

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


The execution and submission state machines govern their own stages. `TRANSITIONS` in `app/application_tracking/models.py` validates persisted run transitions. A restarted in-flight run becomes interrupted; it does not resume. Resting filled/partially-filled records retain their last result without claiming a live browser.

## Greenhouse submission

```text
preparing -> ready_for_submission -> awaiting_final_confirmation -> submitting -> submitted | submission_unknown
blocked | failed_before_submission | cancelled (no click)
submission_unknown -> submitted | not_submitted (explicit user reconciliation)
```

The attempt is claimed atomically before one native click. Positive portal evidence or explicit recorded reconciliation establishes the outcome. Never retry an uncertain submission. See [submission SOP](application-submission.md).

## Workday session lifecycle

```text
successful browser opening -> active
active -> active (inspection/review/fill events)
active -> closed (explicit close)
active -> session_lost (inspection/session failure)
active -> interrupted (process startup recovery)
```

One run is anchored to the supplied posting and spans manual page navigation, repeated reviews and fill attempts. `closed`, `session_lost` and `interrupted` do not accept further page events. A new browser opening starts a new run; no restoration or retry occurs. Page events record inspection, review and fill outcomes independently of session state. A blocked inspection is not application completion; a fill uncertainty cannot be success.

## User reports and evidence

For both providers, `not_reported`, `reported_submitted` and `reported_not_submitted` are user reports, not technical states. Workday has no technical submission action or outcome state. A report can be changed on a terminal run without reopening it. Greenhouse reconciliation is a separate operation on an unknown technical submission.

See [tracking SOP](application-tracking.md#workday-session-tracking-m16) and [data contracts](data-contracts.md#workday-tracking-contracts-m16) for fields/routes. Verification must cover legal transitions, restart interruption, approval failure, uncertainty, report independence and no private values in persisted events. Recorded results and live limits are in [progress](../progress.md).
