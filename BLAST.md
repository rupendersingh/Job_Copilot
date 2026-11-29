# JobCopilot — B.L.A.S.T. Project Constitution

Current rules consolidated 2026-11-29. This consolidation changes documentation, not application behavior or user acceptance. [Historical decisions and original text](docs/archive/2026-11-29-before-cleanup/BLAST.md) are evidence only. Section numbers 0–17 are retained for existing references.

## 0. Identity and mission

Prepare one accurate application using verified local candidate facts, human review, approved filling and live read-back. Keep unknown, ambiguous, unsupported and unverified information visible. Build the smallest testable increment.

## 1. Scope and constraints

- Local Python 3.11, FastAPI, Jinja2 plain HTML forms, Playwright/Chromium, Pydantic v2, SQLite and YAML. No React; HTMX and new dependencies/frameworks need separate approval.
- One application at a time. Greenhouse supports controlled filling and the narrowly approved submission action in section 13. Workday uses the current-page workflow in section 16.
- No bulk/concurrent/scheduled applications, automated LinkedIn activity, cloud hosting, multi-user features, autonomous browser/agent frameworks, vector databases or speculative infrastructure.
- No automated account creation, credential/password/OTP handling, CAPTCHA solving or access-control bypass. The user handles sign-in and security gates.
- LLM integration and other ATS providers remain deferred pending separate authorization. Repeatable Workday employment, education and language filling remain deferred.

## 2. Documentation authority and initialization

Current user instructions govern the authorized task. This constitution owns project policy; [task_plan.md](task_plan.md) owns current milestone status; architecture SOPs own implemented contracts; [progress.md](progress.md) owns verification records; [findings.md](findings.md) owns decisions and unresolved questions. [CHATGPT_HANDOFF.md](CHATGPT_HANDOFF.md) is a short entry point, not a second status ledger. Archived documents do not override current rules.

Before changes, read these controls and relevant SOPs. Initialization is complete; do not recreate Task 0 or ask again for settled schema, UI or retention decisions. The older Job Apply Automation project is a read-only reference: no modifications or wholesale copying of its profiles, sessions, database or code. Use only explicitly selected facts or lessons, preserving the source.

## 3. Blueprint and architecture

Use a modular monolith organized by feature under `app/`; each feature owns its models, services, routes and repository as applicable. Keep tests in `tests/test_*.py`, templates in `app/templates/`, CSS in `app/static/`, and SOPs in `architecture/`. Create only needed modules. The original layer-folder proposal is archived, not an implementation requirement.

## 4. Connectivity and verification

Verify the relevant local API, browser or database boundary for changed behavior. Distinguish synthetic/local fixtures, isolated Playwright external access, system-browser observations and supervised live application evidence. A fixture or `data:` URL never proves public-site behavior. Diagnose denied networking without bypassing security controls. Never turn an attempted operation into a success claim.

## 5. Data contracts

The implemented [data contracts](architecture/data-contracts.md) and [lifecycle](architecture/application-lifecycle.md) replace the original conceptual shapes.

- Preserve job source URLs and explicit extraction issues; unknown facts stay unknown. Job facts and candidate facts are separate.
- YAML candidate facts must be supplied or verified by the user. Do not infer employment dates, qualifications, salary periods, consent, authorization or demographic facts. AI drafts stay unverified; explicit approval records user-verified provenance.
- Preserve existing profile facts and reusable answers. Validate explicit changes with Pydantic and save atomically. Never store credentials or silently write application corrections back to the profile.
- Discovery, mappings, reviews and signed approval artifacts are transient. Persist only the documented job/tracking/submission records; do not persist candidate answers or browser sessions.
- A proposal is not approval. Pending, rejected, ambiguous, unsupported or unmapped values cannot be filled. Reliable locators require current uniqueness, visibility and compatibility checks.

## 6. Architecture and implementation discipline

Document the relevant workflow before or alongside behavior changes. SOPs describe scope, preconditions, inputs/outputs, processing, safety, failure/retry behavior, privacy and meaningful verification. FastAPI coordinates deterministic services; ATS selectors and browser actions belong behind the adapter boundary. Keep typed boundaries and focused modules.

No application LLM may control the browser, invent facts, approve its own proposals or bypass validation. Any future model output requires schema validation, candidate evidence and human review. Supervised development browser checks remain limited to the specific actions the user authorizes; one-time approval is not production authorization.

## 7. User interface

Show the application identity, current state, proposed sources, missing required answers, manual controls and verification failures clearly. Permit rejection/correction of eligible proposals and safe cancellation. Never mark a write successful before read-back. Result/history screens minimize values; review screens and the separately confirmed filename preview disclose only what the user needs to approve. History reflects persisted state and distinguishes portal evidence from the user's report.

## 8. Execution and release gates

Workflows start from explicit user actions. Verify signed review, page binding, freshness, gates and field compatibility before filling; require separate upload confirmation. Preserve pre-existing values. Inspect uncertain outcomes before any new attempt; never blindly retry a fill or submission. Workday consumes each review after one fill attempt.

Completion evidence includes updated SOP/contracts, relevant passing checks, failure/handoff coverage, privacy review and an understandable result. User acceptance and permission for another milestone are separate. Missing live evidence remains missing even after acceptance. Full regression and status-record timing follow section 11.

## 9. Implementation plan

Use the authoritative [milestone status table](task_plan.md#current-milestone-status). Numbering is fixed: M8 filling, M9 controlled Greenhouse submission, M10 tracking, M11 V1 reliability; M12–M16 Workday; M17 proposed saved-answer changes. Do not infer acceptance of an earlier milestone from authorization or completion of a later one.

## 10. Global invariants and privacy

1. Never invent candidate facts or silently hide uncertainty.
2. Human approval precedes filling; saved answers still require the current review flow.
3. Submission follows section 13 for Greenhouse; Workday submission stays manual.
4. One application at a time; no bulk or concurrent runs.
5. Read back live values; an API return alone is not success.
6. Validate and persist the documented meaningful states/events.
7. Fail closed on uncertain browser state, approval or access gates; hand unsupported fields to the user.
8. Never bypass security gates or access controls.
9. Never collect, infer, type or persist passwords, OTPs or sign-in credentials.
10. Minimize local evidence; no candidate values in public docs, fixtures, logs or screenshots.
11. Keep profiles, resumes, databases, `.tmp/`, logs, secrets and browser state out of version control. Browser contexts are non-persistent; no cookie/session export.
12. Deterministic orchestration validates every action.
13. Use relevant checks and honest evidence before progression.
14. No new scope, provider, dependency or framework without authorization.
15. Keep current SOPs aligned; routine status updates follow section 11.

Retention: candidate profiles/resumes and application history remain until explicitly deleted. Evidence/screenshots/logs have a 30-day retention period; successful temporary files are deleted after processing and failed-run temporary files after 7 days. There is no automated cleanup job. Development/reconnaissance artifacts in `.tmp/` are included in this policy; the project owner performs manual cleanup, or an agent does so only within an explicitly authorized cleanup task. This documentation change performs no deletion. Job records preserve source URLs, including supplied query strings; tracking URLs are sanitized separately.

## 11. Coding agent operating rules

1. Read current controls and relevant SOPs; identify the authorized task.
2. Inspect existing code and state the intended files before significant edits.
3. Complete only authorized work with small, focused changes. Do not advance milestones automatically.
4. Update technical SOPs/contracts before or alongside behavior changes. This is distinct from routine status/handoff logging.
5. Run focused checks during implementation. Run full regression and update routine status/handoff records only after the user confirms milestone completion, unless they separately request a document update. A document request does not authorize regression or imply acceptance.
6. Report exact commands/results and separate fixture evidence from live observations. Do not repeat checks without a reason.
7. Review changes for unrelated edits and private data. Do not invent missing acceptance or verification records.
8. Ask only about material unresolved requirements; do not ask again for recorded decisions.

Completion report: task, changes, verification, limitations, plan impact and next task. Naming a next task does not authorize starting it.

## 12. Current work entry point

Initialization is complete. Use [task_plan.md](task_plan.md) and [CHATGPT_HANDOFF.md](CHATGPT_HANDOFF.md) for the current task and remaining gaps. Historical process IDs, readiness signals and browser observations must be refreshed before any new live action.

## 13. Controlled Greenhouse submission

After a completed fill, recheck the signed approval, page identity/structure, values, required-field attestations and submission target. Only explicit confirmation for that exact application on the local final-review screen permits one native submit click. Claim the attempt atomically before clicking. Require positive portal evidence for `submitted`; otherwise record `submission_unknown` and never retry. User reconciliation is distinct from a routine history report and remains available after restart. No scripted submission, direct HTTP submission or keyboard shortcut. See [submission SOP](architecture/application-submission.md).

## 14. Tracking and milestone numbering

Greenhouse persisted runs begin at verified execution approval; discovery/review remain transient. Technical submission state and user reports are separate. Workday has separate session runs and page events, not a reuse of the Greenhouse submission state machine. See [tracking SOP](architecture/application-tracking.md).

## 15. Acceptance evidence

The user accepted V1 on 2026-11-12 with recorded limitations retained. Current acceptance records and verification references belong in [task_plan.md](task_plan.md). Acceptance does not establish an unobserved live write, upload, confirmation page or end-to-end journey. Missing closure evidence is recorded explicitly.

## 16. Workday extension and evidence boundary

The Workday extension was approved 2026-11-22; each milestone requires its own authorization. The user signs in and navigates manually in a fresh temporary browser. Review, approve, fill and read back one captured page at a time. Production code never clicks Workday Next, Save, Add or Submit; the Greenhouse submission permission does not extend to Workday. One-time supervised navigation permissions do not amend this production rule.

Custom controls remain narrowly scoped adapter code. The standing rule requires live verification before adding supported custom controls; unverified controls stay unsupported/manual. Current code includes date/upload handlers with fixture write verification and live structural/read-back observations only. The threshold for treating that evidence as sufficient live verification remains unresolved (D1 in [findings.md](findings.md#open-decisions-and-evidence-gaps)). This consolidation neither weakens the rule nor disables/reclassifies existing code. It does not authorize new live writes or broaden support. See the [capability/evidence matrix](architecture/workday.md#capabilities-and-evidence).

M17's saved-answer reuse without per-field approval and deterministic similar-question matching remain a separately gated proposal. They do not change today's approval rules. Repeatable sections and controlled Workday submission remain deferred.

## 17. Restricted-question switch

By the user's 2026-11-22 decision, `RESTRICTED_QUESTIONS_ENABLED = False`: work authorization, sponsorship, citizenship, demographic, disability, veteran and EEO category restrictions are dormant. Credentials remain restricted regardless of the switch. Questions may use verified exact saved answers or eligible explicitly approved input; never infer answers. Forbidden profile mapping sources remain forbidden. The user must decide any rewritten/reactivated list. Toggling the rules invalidates outstanding reviews. See [mapping rules](architecture/field-mapping.md#restricted-field-rules).
