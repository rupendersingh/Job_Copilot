# Findings and Decisions

Current decision index, consolidated 2026-11-29. Historical discoveries, original evidence and resolved questions remain in the [archived findings](docs/archive/2026-11-29-before-cleanup/findings.md). They do not define current authorization or session state. Milestone status is in [task_plan.md](task_plan.md).

## Decisions in force

- Local feature packages, FastAPI/Jinja2 plain HTML forms; HTMX/new frameworks require separate approval. No LLM integration.
- Explicit first/last-name facts and optional address/postal strings are supported; names are not split and postal leading zeros are preserved. The legacy source remains read-only. Source enrichment preserves prior facts and answers and treats embedded instructions as inert data. Known human provenance can be verified; unknown/AI provenance cannot.
- Saved exact answers remain proposals requiring review. The proposed M17 bypass and similar-question matching are not implemented or authorized.
- Credentials are always restricted; the question-category switch is dormant. `application_preferences.work_authorization` and `requires_sponsorship` remain forbidden mapping sources. No answer is inferred.
- Greenhouse final inspection alone tolerates a removed, nonrestricted file field JobCopilot did not upload to, with explicit user attestation. JobCopilot-uploaded files whose inputs disappear still block. See [submission SOP](architecture/application-submission.md).
- Workday labels must exclude selected captions, instruction/error text and selected-item displays. Earlier structural captures leaked an answer in `promptAriaInstruction`; the corrected procedure and synthetic fixtures preserve that privacy lesson.
- Workday tracking is separate from Greenhouse technical submission. Reports never establish portal evidence; restart interrupts active sessions without retry or sign-in restoration.
- Runtime state and tooling availability must be checked afresh. Historical browser/PID ownership failures, terminal IDs and readiness messages are not current session facts.

## Open decisions and evidence gaps

| ID | Gap | Disposition |
|---|---|---|
| E1 | M16 closure records 651 passed, 1 failed, 1 warning before the SQLite-boundary fix; post-fix focused runs passed 12 and 51 checks, but no second full run was performed | Post-fix full-suite evidence gap. The initial audit missed the later closure entry; current records now retain the failure, correction and verification limits. |
| D1 | BLAST requires live verification before supported custom controls; implemented date/upload write paths have fixture evidence and live structure/read-back only | Requires policy decision on evidence threshold; no policy change or new live action approved here. |
| E2 | M14/M15 acceptance not recorded | Leave not recorded; M16 completion is independent. |
| E3 | Workday new date write/upload, successful new values in the M16 session, Review DOM/journey and manual reporting unverified live | Retain limits; fixture success is not live evidence. |
| E4 | Real Greenhouse Submit/confirmation behavior not established by the retained non-submitting validation | Retain narrow confirmation vocabulary/unknown-outcome behavior; no real submission authorized by this record. |

Proposed wording for D1, **not adopted**: "A custom-control write is live-verified only after a separately authorized write on the exact recognized widget shape passes read-back. Structural observation and reading a pre-existing value establish discovery/read-back evidence only. Until a write is verified, label the implemented handler as fixture-verified with live write verification pending; do not claim general live support." Whether existing fixture-verified date/upload handlers should remain available before that evidence is a separate decision with possible code/UI impact. The standing rule is preserved; this cleanup neither loosens it nor changes runtime eligibility.

## Retained limitations and deferred questions

- Generic review correction is limited to eligible matched fields; manual entry for fields without proposals remains a deferred design question. No silent profile updates.
- Pre-existing values are preserved; a correction/overwrite flow and expanded boolean/checkbox mapping need separate scope. Exact saved relocation answers do not imply general boolean inference.
- Generic Greenhouse discovery reports are not signed/server-fetched by the review API; Workday uses server-owned page binding. Broader authenticity changes remain deferred.
- Greenhouse job extraction is best-effort: the retained live run extracted the title and reported other fields missing. Improving parser coverage is separate work.
- Greenhouse history filters, deletion of individual report events and other history enhancements remain deferred. Workday stores only the latest manual report, not a report-change timeline.
- Fixed browser timeouts, limited confirmation vocabulary, unsupported Greenhouse custom/iframe controls, Workday repeatable sections and unknown employer variations remain documented limits in their SOPs.
- No automated retention job exists. The project owner handles manual cleanup, or authorizes a scoped cleanup task. Historical stray-process observations must be rechecked before any termination; nothing is deleted or stopped here.

## Resolved historical questions

First/last-name schema support was added 2026-11-17; optional address/postal fields and explicit answer enrichment followed 2026-11-26. Plain HTML forms and milestone numbering are settled. The old "Current First Task", pending HTMX choice and obsolete numbering are archived, not open decisions.
