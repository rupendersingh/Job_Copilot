# Documentation audit disposition

Implemented 2026-11-29 under the user's explicit cleanup request. [Current status](../task_plan.md), [policy](../BLAST.md), [open decisions](../findings.md#open-decisions-and-evidence-gaps), and [historical archive](archive/README.md) have distinct roles.

| Finding | Disposition | Change or remaining work |
|---|---|---|
| Conflicting milestone status | Resolved | One status table separates authorization, implementation, fixture/live evidence and acceptance; agent guides link to it. |
| M16 final regression evidence | Initial finding corrected; post-fix gap remains (E1) | Later closure records 651 passed, 1 failed, 1 warning; persistence fix then 12 and 51 focused checks passed. No second full run. Preserved exact evidence without rerunning regression. |
| M15 checked boxes versus pending prose | Resolved | Replaced mixed checkbox semantics with independent status/evidence columns. |
| Live verification threshold | Requires policy decision (D1) | Preserved standing rule and existing runtime description; proposed exact wording in findings, not adopted. |
| Stale README controls/category rules | Resolved | Current Workday workflow/evidence, separate upload preview, history and dormant-category behavior documented. |
| URL sanitization overclaim | Resolved | Distinguished preserved job source URLs from sanitized tracking URLs. |
| Missing M16 contracts | Resolved | Tables, event vocabulary, transaction boundaries, session lifecycle, routes, errors and report limitations documented from current code. |
| Per-task versus milestone update rules | Resolved | Technical SOP maintenance separated from gated routine status/regression updates. |
| Unbuilt lifecycle/current Task 0/proposal text | Resolved | Current implemented contracts first; originals archived. |
| Retention ambiguity | Resolved as documentation | Development artifacts included; manual owner/scoped cleanup described. No cleanup implementation or deletion. |
| Duplicate histories/test narratives | Resolved in active controls | Archived complete originals; current progress links to detailed historical evidence. Operational technical detail retained in SOPs. |
| Stale session instructions | Resolved | Current handoff requires fresh runtime/readiness checks; historical IDs remain only in archive. |
| Missing earlier acceptance | Missing evidence (E2) | M14/M15 stay not recorded; no inference from M16. |

## Verification

Documentation-only checks cover relative links/anchors, fences, contradictory active phrases, archive hash integrity and unchanged application/test/dependency hashes. Results are recorded in [progress](../progress.md). No application tests, regression, browser interaction or candidate-data edits are part of this cleanup.
