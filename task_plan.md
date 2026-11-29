# JobCopilot Task Plan

This is the single current milestone-status ledger, reconciled 2026-11-29. Policy is in [BLAST.md](BLAST.md). [Historical checklists and acceptance records](docs/archive/2026-11-29-before-cleanup/task_plan.md) are retained as evidence, not current instructions.

## Current milestone status

Implementation, fixture verification, live verification and user acceptance are independent. Counts below are recorded historical results, not checks rerun for this cleanup.

| Milestone | Authorization | Implementation | Fixture/local verification | Live verification and limits | User acceptance |
|---|---|---|---|---|---|
| M0 — Blueprint | Recorded | Complete | Documentation/setup records | Not applicable | Foundation decisions recorded |
| M1–M11 — Greenhouse V1 | Recorded | Implemented | Accepted M11 baseline: 478 passed, 1 warning; later changes have separate records | Supervised synthetic-data journey 18/18; no actual Submit click; real confirmation remains unverified | M1–M11 and V1 accepted 2026-11-12 |
| M12 — Workday reconnaissance | 2026-11-22 | Facts and five fixtures | Synthetic privacy/fixture checks recorded | One Mavenir site; Review DOM and live gate behavior not established | Accepted 2026-11-23, gaps retained |
| M13 — Current-page discovery | Recorded | Implemented | Baseline 531 passed; later helper correction 93 focused passed, 1 warning | Posting navigation and user-observed scanned fields; not universal widget support | Accepted 2026-11-23 |
| M14 — Per-page mapping/review | 2026-11-25 | Implemented; later address/profile enrichment | M14 baseline 556 passed; enrichment 572 passed, 1 warning | Later M16 session recorded four page reviews; no universal page/employer validation | Not recorded |
| M15 — Approved filling/widgets | 2026-11-26; remaining items authorized | Text, scoped phone/date/resume handlers and static guard implemented | Focused fill/review/static evidence; date/upload write paths fixture-verified | Phone selection observed; date/attachment existing-value read-back observed; no live date write/upload; later fill preserved seven values, zero verified writes | Not recorded; evidence gaps remain |
| M16 — Workday tracking/reliability | 2026-11-28 | Separate session runs/events, history/report, restart recovery | Full run: 651 passed, 1 failed, 1 warning; SQLite-boundary fix followed by 12 and 51 passing focused checks; compilation passed; no post-fix full run | Four reviews in one run; seven existing values preserved; restart interruption observed; Review journey, new writes and manual reporting unverified live | Completion confirmed 2026-11-29 with limits retained; post-fix full regression not performed in the closure record |
| M17 — Saved-answer changes | Not authorized | Not started | None | None | Not recorded |

M16 completion does not imply M14 or M15 acceptance. The 572-pass enrichment result predates M15/M16. See [verification records](progress.md) for exact commands and limits.

## Outstanding evidence and decisions

- E1: The later M16 closure record reports full regression at 651 passed, 1 failed, 1 warning, followed by the SQLite-boundary correction and passing focused checks. It explicitly records no second full run. Do not claim a fully passing final suite. This documentation task does not rerun regression.
- D1: Resolve the live-verification threshold for date/upload support without conflating structural observation with a successful write; proposed wording is in [findings.md](findings.md#open-decisions-and-evidence-gaps).
- M14/M15 acceptance is not recorded. Preserve that status until an explicit decision is available.
- Retain the [Workday capability/evidence limits](architecture/workday.md#capabilities-and-evidence), including missing Review DOM, successful new writes, live upload and live manual-report verification. No live action is authorized by listing a gap.

## M17 proposed deliverables — not authorized

1. Optional save-for-future on eligible corrected/manual answers, using `ProfileService` and explicit user-supplied/verified provenance; alternative wordings.
2. Exact and deterministic similar-question matching using fixed normalized word overlap; proposed approval bypass limited to saved verified answers. Credential/enabled restricted categories never match; choices require an exact option. No LLM.
3. Final-check screen listing every reused answer, source question, target question and exact/similar match before submission.
4. Meaningful tests for unrelated questions, restricted categories, choices, provenance and no save without the user's explicit choice.

These are future scope, not current behavior. Repeatable employment/education filling and controlled Workday submission require separate approval.

## Documentation cleanup — authorized 2026-11-29

The user requested implementation of the audited cleanup plan. Deliverables: current status table, concise controls/handoff, current architecture and README, preserved history, and [audit disposition](docs/documentation-audit.md). Documentation checks only; no application behavior changes or new milestone acceptance.
