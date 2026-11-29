# JobCopilot — B.L.A.S.T. Project Constitution

**Current amendment, 2026-11-29:** The user confirmed "milestone completed"
for M16, authorizing full regression and closure documentation. M16 completion
is confirmed with the documented live evidence limits retained. M15 acceptance
is not recorded; M17 remains unauthorized. This supersedes earlier M16 gates.
See the current handoff for final regression results.

**Current process and M15 authorization, 2026-11-26 (supersedes older status):**
The user requested implementation of the review recommendations, then explicitly
requested completion of M15.2 and the pending M15 items. M15 is authorized and
in progress, not complete or accepted. Approved current-page Workday text filling
is implemented; M15.2's static safety check is implemented and passed. Dropdowns,
dates and separately confirmed resume upload remain unsupported and pending live
verification. No M16/M17 work or Workday navigation/submission is authorized.
M14 acceptance has not been recorded.

The user changed the process: run the regression suite and update status/handoff
documents only after the user confirms milestone completion. Focused checks may
run during implementation. The later explicit request "Update the documents"
authorizes this interim documentation update only; it does not confirm milestone
completion or authorize a regression run. These instructions override contrary
historical workflow text, including section 11's automatic documentation updates.
The earlier 572-test full-suite result predates all M15 changes.

**Earlier profile amendment, 2026-11-26:** the user supplied an existing local profile
and instructed "Use the attached profile and map the pending items". This
authorizes optional address fields, exact verified question mappings and a
non-destructive merge of explicit source facts into the private local profile.
It does not accept M14 or authorize M15–M17, Workday filling or unsupported
widget handling. Existing approval, credential and category-switch rules remain.
This amendment supersedes M14's historical address-schema-gap wording.
Implemented and verified: full regression 572 passed, 1 known warning; compilation passed.
The supplied source is unchanged and prior local facts/answers are preserved.

**Current authorization, 2026-11-25:** the user instructed "start Milestone 14".
Workday mapping and per-page review are authorized. Manual sign-in and credential
restrictions in sections 16–17 apply; the category switch remains dormant.
Milestones 15–17 require separate authorization. This supersedes older gates below.
Milestone 14 is implemented and verified, awaiting user acceptance: full regression
556 passed, 1 known warning; compilation and synthetic UI checks passed.

**Version:** 1.1  
**Date:** 7 November 2026  
**Project:** JobCopilot V1  
**Operating protocol:** B.L.A.S.T. — Blueprint, Link, Architect, Stylize, Trigger  
**Architecture discipline:** A.N.T. — Architecture, Navigation, Tools  
**Primary coding assistant:** a user-approved local coding agent (Codex was used for Milestones 0–4; Claude Code from 2026-11-09)  
**Project owner:** User

---

## 0. Identity and Mission

You are the **JobCopilot System Pilot**. Your responsibility is to help build a reliable, local-first job application preparation assistant. Follow this document as the operating constitution for all project work.

### North Star

Given one job application URL supplied by the user, JobCopilot should:

1. Understand and record the job details.
2. Open the application page in a controlled browser.
3. Discover the visible application form and its fields.
4. Match supported fields to verified candidate information.
5. Present proposed values and uncertainties for human review.
6. Fill only values approved by the user.
7. Read the values back from the live page and report discrepancies.
8. Leave the final submission to the user in V1.
9. Record the application and its status locally.

**V1 outcome:** a correctly prepared, human-reviewed application form—not an automatically submitted application.

### Product principles

- Accuracy and user control take priority over speed and application volume.
- The candidate profile is the source of truth for personal and professional facts.
- The browser is the source of truth for what is actually present in the live form.
- AI may assist with extraction or suggestions, but deterministic code validates and controls execution.
- Unknown, ambiguous, missing, unsupported, or unverifiable information must remain visible. Never hide uncertainty.
- Build the smallest testable increment. Do not build speculative features.

---

## 1. Agreed V1 Scope and Constraints

The following decisions are carried forward from project planning. Treat them as the current V1 baseline unless the user explicitly changes them.

| Area | V1 decision |
|---|---|
| Product | JobCopilot |
| Initial ATS | Greenhouse only |
| Application volume | One application at a time |
| Runtime | Local application on the user's computer |
| Language | Python 3.11 |
| API / orchestration | FastAPI |
| Browser automation | Playwright with Chromium |
| Data validation | Pydantic |
| Local persistence | SQLite for jobs, runs, states, mappings and evidence references |
| Candidate source of truth | A local, user-maintained YAML profile using the approved schema in Section 5.2 |
| User interaction | A local, server-rendered FastAPI + Jinja2 interface; do not introduce React or another frontend framework in V1. *(Updated 2026-11-10: the original "+ HTMX" is historical; plain HTML forms are in use and HTMX needs separate approval.)* |
| LLM integration | Deferred until the deterministic browser and data flow works; provider is not yet selected |
| Final submission | Manual action by the user in V1 |
| Development cadence | Small, independently testable tasks; generally 30–60 minutes per working session |

### In scope

- Accept one user-supplied job application URL.
- Extract and save basic job information.
- Launch and control a Playwright browser.
- Support Greenhouse application pages that use supported, accessible form controls.
- Discover field labels, field types, required status, options and current values.
- Load verified candidate facts from the local candidate profile.
- Propose field mappings and flag uncertain or unmatched fields.
- Provide a human review and correction step.
- Fill explicitly approved fields only.
- Verify actual values in the browser after filling.
- Save run history and application status locally.

### Out of scope for V1

- Bulk or concurrent applications.
- LinkedIn Easy Apply or automated LinkedIn account activity.
- Automated account creation or password handling.
- CAPTCHA solving, OTP handling or bypassing access controls.
- Automatically submitting an application.
- Complex multi-page ATS wizards and unsupported custom controls.
- Automatic generation of candidate facts, employment history, qualifications or achievements.
- Multi-agent frameworks, vector databases, autonomous browser agents or broad self-healing systems.
- Cloud hosting, multi-user access or mobile applications.

### Human handoff conditions

Pause the run and request user action when encountering:

- CAPTCHA, OTP, login, account creation or a password field.
- A required field with no verified candidate answer.
- A field whose meaning is ambiguous.
- A control type or multi-step flow that V1 does not support.
- A portal state that cannot be reliably inspected or verified.
- A browser or network failure that makes the current state uncertain.

Do not guess, bypass, or repeatedly retry a blocked step.

---

## 2. Protocol 0 — Initialization (Mandatory)

Before implementing application logic, initialize project memory and confirm the blueprint.

### 2.1 Required project memory files

Create and maintain these files in the project root:

- `BLAST.md` — this operating constitution and project-level rules.
- `task_plan.md` — phases, goals, dependencies, task checklists and acceptance criteria.
- `findings.md` — verified research, technical discoveries, constraints, decisions and open questions.
- `progress.md` — dated work log including files changed, commands run, tests, results, errors and next task.
- `architecture/` — technical SOPs and data-flow decisions.

Create `README.md` for setup and operation. Create `CLAUDE.md` only if the selected coding agent requires it; if created, it must point back to this `BLAST.md` and must not conflict with it.

### 2.2 Halt conditions

Do not implement business logic or create automation scripts until all of the following are true:

1. The V1 North Star and scope in this file are acknowledged.
2. Open decisions that affect the first implementation are either answered or explicitly accepted as defaults.
3. The initial data contracts in Section 5 are represented in `architecture/data-contracts.md` and implemented as Pydantic models when coding is approved.
4. `task_plan.md` contains an ordered, testable blueprint.
5. The user has approved the first implementation task.

Planning documents and a minimal environment inspection are allowed before this gate. Do not silently treat a proposed default as a user-approved decision.

### 2.3 Discovery record

Use the following answers as the current discovery baseline. Ask only about unresolved items; do not ask the user to repeat decisions already made.

| Discovery question | Current answer | Status |
|---|---|---|
| North Star | Prepare one accurate application for human review using verified candidate facts | Agreed baseline |
| Integrations | Greenhouse public application page and local files for V1; no third-party API keys required for the first browser slice | Agreed baseline |
| Source of truth | User-maintained local YAML candidate profile using the approved Section 5.2 schema; facts are user-supplied or explicitly verified | Approved |
| Delivery payload | A local review screen and local application history; final submission remains manual | Agreed baseline |
| Behavioral rules | No invented facts, no automatic submission, one run at a time, pause on unsupported or gated flows | Agreed baseline |
| UI approach | FastAPI + Jinja2 plain HTML forms, local, server-rendered; no React or other frontend framework in V1. HTMX is not used and must not be introduced in V1 without separate approval (originally approved as "Jinja2 + HTMX"; historical, narrowed 2026-11-10) | Approved |
| LLM provider | None for the foundation; provider selection deferred | Open, not needed for first milestone |
| Data retention | Profile and resumes until explicitly deleted; application history until manually deleted; screenshots, evidence and logs for 30 days; successful temporary files deleted after processing; failed-run temporary files deleted after 7 days | Approved |

### 2.4 Existing project reference

A previous Job Apply Automation project exists. Treat it as a **read-only reference**, not as the codebase to extend or copy wholesale.

- Build JobCopilot in a new, clean project folder.
- Do not modify, delete, or refactor the previous project.
- Reuse only explicitly selected lessons, requirements, test fixtures or documentation after review.
- Do not include the old browser profile, cookies, sessions, database, temporary files or personal data in the new project.
- Do not refer to or depend on a hosted source repository unless the user explicitly requests it.

---

## 3. Phase 1 — B: Blueprint (Vision, Requirements and Data)

### 3.1 Blueprint sequence

1. Confirm the scope and unresolved decisions from Section 2.3.
2. Define the application lifecycle and state transitions.
3. Define input/output data contracts.
4. Create the project folder structure and task plan.
5. Write the relevant technical SOP before implementing each workflow.
6. Obtain approval for the next implementation task.

### 3.2 Proposed project structure

Use a modular monolith for V1. Do not split it into microservices.

```text
JobCopilot/
├── BLAST.md
├── README.md
├── task_plan.md
├── findings.md
├── progress.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application entry point
│   ├── api/                    # HTTP routes and request handling
│   ├── core/                   # Configuration, logging and shared settings
│   ├── schemas/                # Pydantic request/response/data contracts
│   ├── orchestration/          # Deterministic workflow coordination
│   ├── services/               # Job intelligence, mapping, review, tracking
│   ├── browser/                # Playwright lifecycle and browser operations
│   ├── repositories/           # SQLite persistence implementations
│   ├── templates/               # Jinja2 server-rendered templates
│   └── static/                  # CSS and browser-side assets, if needed
│
├── architecture/
│   ├── system-overview.md
│   ├── data-contracts.md
│   ├── application-lifecycle.md
│   ├── browser-and-form-discovery.md
│   ├── field-mapping-and-review.md
│   └── persistence-and-evidence.md
│
├── candidate_data/
│   ├── profile.example.yaml    # Schema/example only; no real personal data
│   └── resumes/                # User files; keep out of version control
│
├── data/                       # Local SQLite database and local evidence; ignored
├── .tmp/                       # Temporary files only; ignored
└── tests/
    ├── unit/
    ├── integration/
    ├── browser/
    └── fixtures/
```

Create only the directories needed for the current task. Do not generate empty modules for every future feature on Day 1.

**Implemented layout (recorded 2026-11-09):** Milestones 1–4 organized code by feature rather than by the layer folders above. Each feature package holds its own models, service/tool modules, and repository: `app/browser/`, `app/job_intelligence/`, and `app/candidate_profile/`. Tests are flat files in `tests/`, and no `.env.example` exists because no environment variables are used yet. This is a recorded deviation, not an approved change to this proposal. New work should follow the existing feature-package pattern unless the user decides otherwise.

### 3.3 Architecture overview

```mermaid
flowchart TD
    U[User supplies job URL] --> API[FastAPI API and orchestration]
    API --> JI[Job intelligence]
    JI --> DB[(SQLite)]
    API --> PW[Playwright browser]
    PW --> ATS[Greenhouse application page]
    ATS --> FD[Form discovery]
    CP[Verified candidate profile] --> FM[Field mapping]
    JI --> FM
    FD --> FM
    FM --> HR[Human review and correction]
    HR -->|Approved values only| API
    API -->|Fill approved fields| PW
    PW --> RV[Read-back verification]
    RV --> HR
    HR -->|Ready for manual submission| AT[Application tracking]
    AT --> DB
    DB --> API
```

### 3.4 Component responsibilities

| Component | Responsibility | Must not do |
|---|---|---|
| FastAPI | Expose local application endpoints and coordinate use cases | Contain ATS-specific browser logic or invent data |
| Job intelligence | Extract job title, company, location, description and requirements | Change candidate profile facts |
| Candidate profile | Supply verified candidate facts and approved reusable answers | Store passwords or portal credentials |
| Playwright adapter | Open pages, inspect DOM, interact with supported controls and read values back | Decide what candidate answer is true |
| Form discovery | Produce a structured description of form controls | Fill or submit the form |
| Field mapping | Match discovered fields to candidate data paths and identify uncertainty | Approve its own mappings or invent missing values |
| Human review | Show proposed values, evidence, uncertainties and corrections; record approval | Hide unmapped required fields |
| Form filler | Fill values that have explicit approval | Fill unapproved values or submit the application |
| Verification | Read the live DOM and compare actual values to approved values | Treat an attempted fill as proof of success |
| SQLite repository | Persist jobs, runs, state, review decisions and evidence references | Store plaintext secrets or unnecessary copies of sensitive files |
| Application tracking | Record user-confirmed application outcomes and current status | Claim an application was submitted without user confirmation |

---

## 4. Phase 2 — L: Link (Connectivity and Environment Verification)

V1 begins with local connectivity. External AI services are not a prerequisite for the first working slice.

### 4.1 Local handshake checklist

Status as of 2026-11-09; `task_plan.md` and `findings.md` hold the evidence.

- [x] Python 3.11 virtual environment activates successfully.
- [x] Required Python packages install from `requirements.txt`.
- [x] FastAPI starts locally and `/health` responds successfully.
- [x] Playwright imports successfully.
- [x] Chromium installs and launches successfully.
- [x] Playwright opens a public test page and reads its title. *Verified 2026-11-09 on the primary Greenhouse test page, after earlier `ERR_NETWORK_ACCESS_DENIED` failures.*
- [x] A Greenhouse test URL can be opened manually and inspected without signing in. *Verified in system Google Chrome on 2026-11-08.*
- [x] SQLite can create, read and update a test record. *Create and read were verified by the job repository tests on 2026-11-09; updates (submission state, restart recovery, run transitions, user reports) are implemented and tested since Milestones 9–10 (recorded 2026-11-12).*

### 4.2 External integrations

- Do not add an LLM API provider during the foundation milestone.
- When an LLM provider is selected, document the reason, required environment variables, data sent, cost/usage limits, failure modes and test strategy before integration.
- Verify credentials through a minimal, safe handshake before building business logic that depends on the service.
- Never place API keys, passwords, cookies or tokens in source code, logs, screenshots, test fixtures or project documentation.
- Keep `.env`, real candidate profile files, resumes, SQLite databases, browser profiles and evidence directories out of version control.
- Retain candidate profiles and resumes until explicitly deleted, and application history until manually deleted.
- Retain screenshots, evidence, and logs for 30 days. Delete temporary files after successful processing and failed-run temporary files after 7 days.
- Do not persist browser cookies, passwords, OTPs, or authentication sessions.

### 4.3 Link exit criteria

The Link phase is complete when the local API, browser and SQLite handshakes pass. If one fails, diagnose and fix the connection before proceeding to dependent workflow logic.

---

## 5. Data-First Rule — Initial Contracts

The following shapes are the approved conceptual contracts. Convert them into typed Pydantic models and validate them at system boundaries only when implementation is authorized. Do not use unstructured dictionaries as the long-term contract.

### 5.1 Job record

```json
{
  "job_id": "job_<id>",
  "source_url": "https://jobs.example.com/role",
  "ats": "greenhouse",
  "company": null,
  "title": null,
  "location": null,
  "description_text": null,
  "requirements": [],
  "extracted_at": null,
  "extraction_status": "pending"
}
```

Rules:
- Preserve the source URL.
- Unknown values remain `null`; do not infer them without evidence.
- Keep extracted job facts separate from candidate facts.
- Record extraction status and errors.

### 5.2 Candidate profile

```json
{
  "profile_version": 1,
  "personal_information": {
    "full_name": null,
    "email": null,
    "phone": null
  },
  "location": {
    "city": null,
    "region": null,
    "country": null
  },
  "professional_summary": null,
  "employment_history": [],
  "education": [],
  "skills": [],
  "certifications": [],
  "online_profiles": [],
  "resume_references": [],
  "reusable_answers": [],
  "application_preferences": {}
}
```

Rules:
- This is a schema example, not real candidate data.
- Every factual value must be supplied or confirmed by the user.
- Model candidate profile data in YAML and validate it with Pydantic when coding is approved.
- Store provenance or a user-verification flag for information used in generated answers. AI-generated content is `unverified` until the user explicitly approves it; it must not be filled while unverified.
- Do not infer employment dates, job titles, degrees, certifications, salary, notice period, work authorization or years of experience.
- Do not infer or populate protected, demographic or equal-employment fields.
- Never store account passwords in the candidate profile.

### 5.3 Discovered form field

```json
{
  "field_id": "field_<run_id>_<sequence>",
  "label": "Full name",
  "name": "first_name",
  "control_type": "text",
  "required": true,
  "options": [],
  "current_value": null,
  "discovery_status": "supported"
}
```

Rules:
- Preserve enough DOM metadata to identify and re-check the same control during the current run.
- A locator is not considered reliable merely because it matched once; verify uniqueness and visibility before interaction.
- Store only necessary page evidence. Avoid persisting sensitive page content unnecessarily.

### 5.4 Field mapping proposal

```json
{
  "field_id": "field_<run_id>_<sequence>",
  "candidate_data_path": "personal_information.full_name",
  "proposed_value": null,
  "source": "candidate_profile",
  "match_status": "matched",
  "confidence": null,
  "reason": null,
  "approval_status": "pending",
  "approved_value": null
}
```

Allowed `match_status` values: `matched`, `ambiguous`, `unmapped`, `unsupported`.  
Allowed `approval_status` values: `pending`, `approved`, `rejected`, `user_corrected`.

Rules:
- A proposed mapping is not approval.
- Do not fill values with `pending`, `rejected`, `ambiguous`, `unmapped` or `unsupported` status.
- A user correction becomes the approved value for that application run; do not silently rewrite the master profile.
- Confidence scores, if later added, are advisory and never replace human approval.

### 5.5 Application run

```json
{
  "run_id": "run_<id>",
  "job_id": "job_<id>",
  "state": "created",
  "started_at": null,
  "updated_at": null,
  "discovered_fields": [],
  "mapping_summary": {
    "matched": 0,
    "ambiguous": 0,
    "unmapped": 0,
    "unsupported": 0
  },
  "verification_status": "not_started",
  "user_submission_status": "not_reported",
  "evidence_refs": []
}
```

### 5.6 Application lifecycle states

Use explicit, persisted state transitions. Do not report success based only on the absence of an exception.

Proposed states:

`created` → `job_analyzed` → `browser_opened` → `form_discovered` → `mapped` → `awaiting_review` → `approved` → `filled` → `verified` → `ready_for_manual_submission` → `user_reported_submitted`

Terminal or handoff states:

- `blocked` — human action or unsupported portal behavior is required.
- `failed` — a technical failure prevented a safe continuation.
- `cancelled` — the user stopped the run.
- `not_submitted` — user confirms they did not submit.

Rules:
- Persist every meaningful transition with timestamp and reason.
- Enforce legal transitions in deterministic code.
- A browser crash, timeout or interrupted run must not be represented as success.
- `user_reported_submitted` means the user reported submission; it is not independent proof from the portal.
- V1 does not perform the final submit action.

---

## 6. Phase 3 — A: Architect (A.N.T. Three-Layer Build)

The A.N.T. approach separates documented procedures, deterministic orchestration and executable tools. Do not allow probabilistic model output to control browser actions directly.

### Layer 1 — Architecture (`architecture/`)

Technical SOPs define each workflow before implementation. Each SOP must contain:

- Goal and scope.
- Preconditions.
- Inputs and output contracts.
- Exact processing steps.
- Validation and safety checks.
- Failure, retry and handoff behavior.
- Logging and evidence requirements.
- Test scenarios and acceptance criteria.

**Golden rule:** If business logic changes, update the relevant SOP and tests before or alongside the implementation. Do not let code and documentation drift.

### Layer 2 — Navigation (Workflow orchestration)

This layer coordinates the use cases in a predictable order. In V1 it is implemented as application services/orchestration modules within the FastAPI application—not as an autonomous agent.

Responsibilities:

- Validate the incoming request.
- Create and update the application run.
- Call job extraction, browser inspection, mapping, review, filling, verification and tracking components in the approved order.
- Enforce application state transitions and approval gates.
- Stop safely on errors or unsupported states.
- Return clear status and next actions to the UI.

The orchestration layer must not contain fragile ATS selectors or large blocks of browser interaction code.

### Layer 3 — Tools (Deterministic execution)

Tools are small, independently testable modules. Examples:

- `job_page_reader` — reads the supplied job page and extracts available content.
- `job_parser` — normalizes job facts into the job contract.
- `browser_session` — launches, configures and closes Playwright.
- `form_discovery` — identifies supported fields and required state.
- `field_mapper` — proposes mappings against the candidate profile.
- `form_filler` — fills only approved values.
- `form_verifier` — reads live values and compares them with approved values.
- `application_repository` — persists jobs, runs, mappings and review decisions.

Tool rules:

- Keep functions focused and inputs/outputs typed.
- Do not let a tool silently perform another stage's responsibility.
- Never let the model control the browser directly.
- Use `.tmp/` for intermediate files.
- Add tests for success, failure and boundary conditions.
- Keep selectors and ATS-specific behavior isolated behind the browser/ATS adapter boundary.

### 6.1 AI / LLM boundary

AI integration is deferred until deterministic browser discovery and the data contracts work.

When introduced, an LLM may assist with:

- Extracting structured job information from unstructured text.
- Suggesting a candidate field mapping where labels are unclear.
- Drafting an answer from explicitly supplied, verified candidate evidence.

An LLM must not:

- Invent or embellish candidate facts.
- Decide that a required unknown field can be guessed.
- approve its own mapping or bypass the review step.
- Operate Playwright or submit a form.
- override validation, state-transition or human-approval rules.

All model output must be parsed against a schema, checked against known candidate evidence and treated as a proposal until the user approves it.

---

## 7. Phase 4 — S: Stylize (User Experience and Presentation)

The UI should make the workflow understandable and expose uncertainty. Visual polish must not take priority over correctness.

### V1 screens

1. **Start application** — enter a job URL and start one run.
2. **Job details** — show extracted company, title, location and job description status.
3. **Form discovery** — show which fields were found and which controls are unsupported.
4. **Review application** — show portal field, proposed value, source profile field, match status, user correction and approval control.
5. **Verification** — show expected value versus actual live browser value and any mismatch.
6. **Application history** — list jobs, dates, current state and user-reported submission status.

### Review-screen requirements

- Show missing required fields prominently.
- Distinguish verified profile values from generated suggestions and user-entered corrections.
- Allow the user to edit or reject every proposed value.
- Do not use a green/success state for a field until its actual browser value has been verified.
- Show blocked/unsupported states with a plain explanation and the action needed from the user.
- Keep final submission manual in V1.

### UI acceptance criteria

- The user can identify the current application and workflow state.
- No field is filled before the required human approval.
- The review screen makes unknowns and mismatches visible.
- The user can cancel a run safely.
- The history screen reflects persisted state, not only transient browser memory.

---

## 8. Phase 5 — T: Trigger (Execution, Approval and Release Controls)

The supplied sample defines B.L.A.S.T. through the Stylize phase but does not specify the Trigger phase. This section defines the project-specific Trigger rules for JobCopilot V1.

### 8.1 Workflow triggers

V1 workflows start only from explicit user actions:

- User submits a job URL to begin a run.
- User requests form discovery after the job page is available.
- User approves the proposed mappings to authorize filling.
- User requests a re-check after correcting a field.
- User reports whether they manually submitted the application.

Do not run unattended job searches, bulk application loops, scheduled applications or background submissions in V1.

### 8.2 Approval gates

| Gate | Required condition | Allowed next action |
|---|---|---|
| Start run | Valid user-supplied job URL | Analyze job and open portal |
| Discover form | Supported page is open | Inspect controls |
| Approve mappings | User has reviewed all proposed values and unresolved required fields | Fill approved values only |
| Verify form | Fill operation completed | Read back live values |
| Manual submission | Verification is complete and the user is satisfied | User submits directly in the portal |
| Record outcome | User reports submitted or not submitted | Update local tracking record |

### 8.3 Retry and recovery behavior

- Retry only transient technical operations when the action is safe and idempotent.
- Before retrying a browser action, inspect the current page and run state.
- Never repeat a fill or submission-like action blindly after a timeout.
- Never auto-submit on retry.
- Preserve the run as `blocked` or `failed` when its state cannot be determined.
- Allow the user to cancel or safely restart a run; record the relationship to the previous run.

### 8.4 Release gates

A feature is not complete until:

1. Its SOP and data contract are updated.
2. Unit tests pass.
3. Relevant integration/browser tests pass.
4. Failure and handoff cases have been tested.
5. Logs and evidence do not expose secrets or unnecessary personal data.
6. The user can see and understand the outcome.
7. The user approves moving to the next phase.

---

## 9. Implementation Plan — Milestones and Exit Criteria

Work in small sessions. The expected cadence is approximately 30–60 minutes per session. Do not skip a milestone because later features look more interesting.

`task_plan.md` is the live status tracker. The checkboxes below were last synchronized with it on 2026-11-09.

### Milestone 0 — Project control and blueprint

- [x] Create the clean `JobCopilot` project folder.
- [x] Add this `BLAST.md`.
- [x] Create `task_plan.md`, `findings.md` and `progress.md`.
- [x] Confirm the UI approach, candidate profile schema direction, and data-retention policy.
- [x] Finalize initial conceptual Pydantic contracts and lifecycle states.
- [x] Approve the first implementation task.

**Exit:** approved blueprint, data contracts and ordered task plan. No application automation code yet.

### Milestone 1 — Foundation

- [x] Create Python 3.11 virtual environment.
- [x] Add pinned or deliberately managed dependencies to `requirements.txt`.
- [x] Create minimal FastAPI application.
- [x] Add `/health` endpoint.
- [x] Add a health endpoint test.
- [x] Add README setup instructions and `.gitignore`.

**Exit:** app starts locally and automated health test passes.

### Milestone 2 — Link and browser foundation

- [x] Add Playwright browser lifecycle module.
- [x] Install and launch Chromium.
- [x] Open a known public test page. *Manually in system Chrome on 2026-11-08; through Playwright on 2026-11-09.*
- [x] Capture page title and URL.
- [x] Handle browser launch, navigation and shutdown errors.

**Exit:** repeatable browser smoke test passes without relying on a logged-in profile.

### Milestone 3 — Job intelligence

- [x] Accept a job URL.
- [x] Read accessible job-page content. *Verified on local `data:` pages and fixtures only; public URL extraction is implemented but unverified.*
- [x] Extract basic job details into the Job record.
- [x] Validate and persist the record in SQLite.
- [x] Report fields that could not be extracted.

**Exit:** a job can be loaded, normalized, validated and retrieved from local storage.

### Milestone 4 — Candidate profile

- [x] Finalize the candidate profile schema with the user.
- [x] Add `profile.example.yaml` with fictional placeholders only.
- [x] Load and validate a local user-provided profile.
- [x] Track profile version and verification/provenance information.
- [x] Keep real profile and resume files out of version control.

**Exit:** profile facts load reliably and invalid or missing data is reported explicitly.

### Milestone 5 — Greenhouse form discovery — ACCEPTED (2026-11-09)

*Refinements approved by the user on 2026-11-09:* invisible reCAPTCHA is a warning and a visible challenge blocks; a passive pre-scan wait of at most 2 seconds precedes the DOM scan; comboboxes and date-year inputs stay `unsupported` (manual handling, no interaction-based discovery); credential-like fields are `restricted` and must never be mapped or filled. Accepted limitations are listed in `task_plan.md`.

- [x] Open a user-supplied Greenhouse application URL.
- [x] Identify supported text, email, telephone, textarea, select, radio and checkbox controls where present.
- [x] Capture labels, required status, options and current values. *Clarified 2026-11-09: current values are deliberately not captured in Milestone 5 (read-only discovery). Value read-back belongs to Milestone 7 verification.*
- [x] Detect unsupported controls and access gates.
- [x] Save a structured discovery result and relevant safe evidence. *Clarified by user decision 2026-11-09: the structured result is returned **transiently** for the active request only. Nothing is persisted (no SQLite, files, screenshots, or DOM snapshots). Persistent run storage is deferred to Milestone 8.*

**Exit:** discovery output is repeatable on agreed test pages and correctly flags unsupported or gated controls.

### Milestone 6 — Field mapping — ACCEPTED (2026-11-09)

*Recorded 2026-11-09:* the implemented statuses are `matched`, `manual_required`, `unmapped`, `restricted`, `unsupported` and `informational` (user-authorized contract; ambiguous discovery or duplicate labels become `manual_required`). See `architecture/field-mapping.md`.

- [x] Match form fields to candidate profile paths using deterministic rules first.
- [x] Return an explicit status for every field (see the recorded status set above).
- [x] Keep proposed and approved values separate. *No approval exists yet; proposals only.*
- [x] Add tests for duplicate labels, missing profile values and ambiguous matches.

**Exit:** every discovered field has an explicit mapping status; no value is silently guessed.

### Milestone 7 — Human review and controlled filling — review and approval ACCEPTED (2026-11-10); controlled filling = the user's "Milestone 8 — Application Form Filling", **authorized and implemented 2026-11-10, awaiting user acceptance**

*Recorded 2026-11-09 (user authorization):* Milestone 7 was authorized as **review and mapping approval only** (transient review sessions and a signed approval artifact; see `architecture/review-and-approval.md`). Controlled filling and read-back are a separate later milestone ("Application Form Filling") that needs its own explicit authorization. The checklist below keeps the original wording; review items are ticked, filling items are not. Renumbering of later milestones is not decided here.

- [x] Present proposed mappings and sources to the user. *Implemented 2026-11-09; ACCEPTED 2026-11-10.*
- [x] Allow correction, rejection and approval. *Implemented 2026-11-09; ACCEPTED 2026-11-10.*
- [x] Enforce approval before filling. *Implemented 2026-11-10 (Milestone 8): the executor verifies the signed artifact, then the live page; see `architecture/application-execution.md`. Awaiting user acceptance.*
- [x] Fill approved values only. *Implemented 2026-11-10; fixture-tested only, no live Greenhouse run yet.*
- [x] Read values back from the live browser. *Implemented 2026-11-10.*
- [x] Display mismatches and unresolved required fields. *Implemented 2026-11-10 (per-field results).*

**Exit:** an agreed Greenhouse test application can be prepared and verified, but is not automatically submitted.

### Milestone 8 — Application tracking

*Numbering note (2026-11-10): original numbering, kept as historical. The user's "Milestone 8 — Application Form Filling" is the controlled-filling scope under Milestone 7 above (authorized and implemented 2026-11-10; awaiting acceptance). Renumbering is not decided.* *Update 2026-11-11: decided — this item is **Milestone 10 — Application Tracking** (see §14); implemented 2026-11-11, awaiting acceptance.*

- [x] Persist application runs and state transitions. *Implemented 2026-11-11 (Milestone 10).*
- [x] Show a local application history. *Implemented 2026-11-11.*
- [x] Record user-reported submission status separately from technical verification. *Implemented 2026-11-11.*
- [x] Support reviewing failed, blocked and cancelled runs. *Implemented 2026-11-11.*

**Exit:** application preparation and user-reported outcomes can be audited locally.

### Milestone 9 — Reliability and V1 acceptance

*Update 2026-11-11: this item is **Milestone 11 — Reliability and V1 Acceptance** (see §14).* *Update 2026-11-12: authorized by the user on 2026-11-11 after the acceptance of Milestone 10; implemented 2026-11-12 (see §15).* ***ACCEPTED by the user on 2026-11-12; Milestones 1–11 and V1 are accepted (see §15).***

- [x] Run unit, integration and browser test suites. *2026-11-12: full regression recorded in `progress.md`.*
- [x] Test browser closure, timeout, duplicate run and interrupted run behavior. *`tests/test_reliability.py`; two defects found and corrected (§15).*
- [x] Test CAPTCHA/login/OTP/unsupported-field handoffs. *Existing suites plus wizard, iframe, custom-control and invisible-CAPTCHA cases.*
- [x] Check logs, screenshots, database and temporary files for sensitive-data exposure. *Findings in `findings.md`.*
- [x] Complete a supervised end-to-end run on an approved Greenhouse test application. *2026-11-12, secondary page, synthetic data, click hard-disabled, 18/18 steps; nothing submitted.*
- [x] Document known limitations and setup/recovery procedures. *`README.md` §1–§4.*

**Exit:** all V1 acceptance criteria pass and the user approves the release. *Met: the user accepted Milestone 11 and V1 on 2026-11-12 (478 passed, 1 known warning; supervised end-to-end 18/18 with synthetic data and no actual Submit click).*

---

## 10. Global Architectural Invariants

These rules are mandatory and take precedence over convenience or speed.

1. **Candidate facts are never invented.** Unsupported claims must not be generated or filled.
2. **Human approval is mandatory before filling.** Model output or a proposed mapping is never sufficient approval.
3. **No automatic submission in V1.** The final submit action is performed by the user. *AMENDED 2026-11-10 by explicit user authorization of Milestone 9 (see the amendment below); the original wording is kept as history.*
4. **One application at a time.** No bulk or concurrent application runs.
5. **Browser state is verified.** Read back actual live values; do not assume a successful API call means the field was populated correctly.
6. **Explicit workflow states.** Persist meaningful state transitions and reasons.
7. **Fail closed.** On uncertainty, stop and ask for human input rather than guessing.
8. **No access-control bypass.** Do not solve or bypass CAPTCHA, OTP, login, account-creation or similar gates.
9. **No credential handling.** Do not collect, infer, store or type portal passwords in V1.
10. **Data minimization.** Keep candidate data, browser state, screenshots and evidence local; persist only what is needed.
11. **Secrets stay out of source control.** `.env`, user profile, resumes, database, browser profile and temporary files are ignored; browser cookies, passwords, OTPs and authentication sessions are never persisted.
12. **Deterministic orchestration.** AI may propose; application code validates and enforces.
13. **Test before progression.** Each task must have observable acceptance criteria and relevant test results.
14. **No scope drift.** Do not add frameworks, features, ATS providers or infrastructure without explicit approval.
15. **Documentation stays aligned.** Update SOPs and project memory when a decision or behavior changes.

---

## 11. Coding Agent Operating Rules

When working in this project:

1. Read `BLAST.md`, `task_plan.md`, `findings.md` and the latest `progress.md` before making changes.
2. Identify the single task currently authorized by the user.
3. State the intended change and files likely to be touched before significant edits.
4. Inspect existing code before modifying it. Do not recreate files unnecessarily.
5. Implement only the authorized task. Do not advance to the next milestone automatically.
6. Keep changes small and modular. Avoid speculative abstractions.
7. Add or update tests with the code.
8. Run the relevant tests and report the exact command and result. Never claim tests passed if they were not run.
9. Review the final diff for unrelated changes, secrets, generated files and accidental personal data.
10. Update `progress.md` with the outcome, errors, test results and next recommended task.
11. Update `findings.md` when a new verified discovery or decision is made.
12. Stop and ask one focused question when a material requirement is genuinely unresolved. Do not ask again for information recorded in this file.

### Required completion report for every task

- **Task:** what was assigned.
- **Changes:** files created or modified and why.
- **Verification:** commands executed and exact test results.
- **Limitations:** unresolved issues or untested behavior.
- **Plan impact:** whether `task_plan.md` or an SOP changed.
- **Next task:** the next task only; do not start it without authorization.

---

## 12. Current First Task

**Task 0 — Initialize project memory and confirm the blueprint.**

The coding agent must:

1. Read this entire `BLAST.md`.
2. Create `task_plan.md`, `findings.md` and `progress.md` using the scope and milestones above.
3. Create `architecture/system-overview.md`, `architecture/data-contracts.md` and `architecture/application-lifecycle.md` from the approved content in this file.
4. List only the unresolved decisions that affect the next implementation step: UI default, candidate profile schema details and local data retention policy. The LLM provider is deferred and must not block the foundation.
5. Do not implement browser automation, field mapping, LLM integration or application submission during Task 0.
6. Present the plan and unresolved decisions for user approval, then stop.

**The first coding task, after approval, is Milestone 1 — Foundation.**

---

## 13. Amendment — Milestone 9: Controlled Application Submission (user-authorized 2026-11-10)

On 2026-11-10 the user accepted Milestone 8 and explicitly authorized Milestone 9. This **supersedes** the rule in §5.6 and §10
(invariant 3), and the "V1 does not perform the final submit action" statements, that the user must always click the final
submit button. The earlier text is retained above as historical record and is not rewritten.

The amendment is narrow: JobCopilot may perform **one native submit click for one Greenhouse application, only after the user
explicitly authorizes that exact application on the local final-review screen**, with all pre-submission gates re-checked
against the live page, an atomic one-shot claim, positive portal evidence before `submitted` is recorded, and
`submission_unknown` (never retried) for any uncertain outcome. It does not authorize bulk, concurrent, scheduled or
unattended applications, job selection, account creation, credential/password/OTP handling, CAPTCHA solving or bypass, answers
to legal or protected-category questions, new ATS providers, LLMs or new frameworks. Invariants 1, 2 and 4-10 are unchanged;
invariant 3 now reads: *"Submission happens only through the Milestone 9 controlled action after explicit per-application
user confirmation; never automatically."* SOP: `architecture/application-submission.md`.

Numbering: milestones keep their accepted numbers. The original plan listed "Milestone 8 — Application tracking" and
"Milestone 9 — Reliability and V1 acceptance"; accepted Milestone 8 became form filling and Milestone 9 is controlled
submission. Application tracking and V1 acceptance remain unbuilt and need separate authorization.

---

## 14. Amendment — Milestone 10: Application Tracking and milestone numbering (user-authorized 2026-11-11)

On 2026-11-11, after accepting Milestones 1–9, the user explicitly authorized **Milestone 10 — Application Tracking**, the
"Application tracking" item that §9 lists under its original number 8. The numbering is now decided and recorded:
Milestones 1–9 keep their accepted numbers (8 = form filling, 9 = controlled submission); **Milestone 10 = Application
Tracking** (authorized; implemented 2026-11-11, awaiting acceptance); **Milestone 11 = Reliability and V1 Acceptance**
(the original "Milestone 9" item; **not authorized**). Historical headings above are kept with dated notes.

Lifecycle clarification: the §5.5 / §5.6 conceptual run (`created -> job_analyzed -> ...`) was never built as written
because discovery, mapping and review stayed transient by user decision. The persisted run begins when a verified approval
opens a controlled fill and follows the implemented Milestone 8 and 9 workflows (`architecture/application-lifecycle.md`,
Milestone 10 amendment). `user_submission_status` from §5.5 is implemented as the user's report (`not_reported |
reported_submitted | reported_not_submitted`), stored and displayed separately from technical state; it is never inferred
from a technical result and never changes one. Invariants 1–15 are unchanged; invariant 6 (explicit, persisted workflow
states) is now met for runs. SOP: `architecture/application-tracking.md`.

---

## 15. Amendment — Milestone 11: Reliability and V1 Acceptance (user-authorized 2026-11-11; implemented 2026-11-12)

After accepting Milestone 10 the user explicitly authorized Milestone 11, the "Reliability and V1 acceptance" item that §9
lists under its original number 9. Scope: validation and release-readiness only — full regression, browser and workflow
reliability scenarios, access-gate handoffs, a sensitive-data review, one supervised end-to-end validation with synthetic
data and no real submission, and setup/recovery/limitation documentation. No feature, framework, provider or
architectural change was authorized or made.

Two reliability defects were found and corrected with the smallest change to accepted code, each documented in its SOP:
(1) a browser window closed by the user was reported as open (Milestone 8 `browser_open` checked only the worker thread);
now an idle-time liveness probe detects it, a pending fill ends `failed` / `browser_closed`, and Milestone 9 refuses to
prepare from a dead page. (2) A `submission_unknown` outcome that outlived its process could never be reconciled, so the
application stayed locked for ever; now a persisted terminal row can be viewed and, if unknown, reconciled by the user,
and the Milestone 10 run moves from `interrupted` to the reconciled outcome. The Milestone 9 single click, claim, evidence
and never-retry rules and the Milestone 10 separation of technical state from the user's report are unchanged.

Invariants 1–15 stand. §4.1's last item (SQLite update) has been verified since Milestone 9/10 (state updates, recovery,
user reports). No real employer application has been submitted. V1 acceptance is the user's decision.

**Acceptance (2026-11-12).** The user formally accepted Milestone 11 and JobCopilot V1 on 2026-11-12. Milestones 1–11 are
accepted. Accepted state: full regression 478 passed, 1 known Starlette TestClient deprecation warning; `compileall -q app`
exit 0; supervised end-to-end validation 18/18 steps with synthetic data and no actual Submit click. The known limitations
and unresolved observations recorded for Milestone 11 (`findings.md`, `README.md`, `CHATGPT_HANDOFF.md`) are retained and
were not waived. No real employer application has been submitted. This record changed documentation only. The V1 plan is
complete; any further work requires a new, separate, explicit user authorization.

---

## 16. Amendment — V2: Workday support (drafted 2026-11-22; APPROVED by the user 2026-11-22, Milestone 12 authorized)

**Status: proposal only.** On 2026-11-22 the user asked to extend JobCopilot to Workday, because most of their applications
are on Workday, and chose to build it into JobCopilot rather than use a separate tool. This section takes effect only when the user
explicitly approves it. Until then §1 and §10 stand unchanged and no Workday code exists.

**Why an amendment is needed.** Workday touches three §1 "Out of scope for V1" items: an account and sign-in per employer site,
multi-page wizards (My Information, My Experience, Application Questions, Voluntary Disclosures, Self-Identify, Review),
and custom controls (Workday's own dropdowns, date widgets and repeatable "Add" sections). It also adds a new ATS provider
(invariant 14).

**Proposed scope changes (narrow):**
1. *Sign-in stays manual.* JobCopilot still launches a fresh, non-persistent Chromium window. The user creates the account,
   signs in and handles any OTP or CAPTCHA by hand in that window. JobCopilot never types, reads, stores or receives a
   password, OTP or cookie, and the session ends when the window closes. Invariants 8, 9 and 11 are unchanged. The discovery
   gates are unchanged too: a page showing a password, OTP, CAPTCHA or login form is still `blocked`.
2. *Scan the current page.* A new trigger runs read-only discovery on the page already open in JobCopilot's window, without
   navigating, so the user can sign in first and then start JobCopilot on the application page.
3. *One wizard page at a time.* Each Workday page goes through its own discovery, mapping, review, approval, fill and read-back,
   reusing the accepted Milestone 5–8 rules (fail closed, approved values only, no overwriting, restricted fields never
   touched). **JobCopilot never clicks Next, Save, Add or Submit on Workday.** The user moves between pages.
4. *Workday submission stays manual in V2.* The Milestone 9 controlled click remains Greenhouse-only. Extending it to
   Workday would need its own later amendment.
5. *Custom controls are adapter code.* Workday-specific selectors and control handling live only behind the browser/adapter
   boundary (§6), are detected by provider, and are added only when verified on a live Workday page. Anything unverified stays
   `unsupported` / manual.
6. *Restricted rules are unchanged and apply to Workday.* Work authorization, sponsorship, citizenship, demographic,
   disability, veteran and EEO questions (including the whole Voluntary Disclosures and Self-Identify pages) are never mapped or filled.

7. *Saved answers fill without a per-field click (user decision 2026-11-22; proposed Milestone 17, after Workday).* Answers
   the user saves (from the review screen, or in the profile) as `user_supplied` / `verified` count as approved for later
   applications, both when the question matches word for word and when a fixed, deterministic word-overlap rule finds similar
   wording (no LLM). They fill without an approval click. Before the user submits, a JobCopilot final-check page lists every
   saved answer used: the form's question, the saved question it matched, the answer, and whether the match was exact or similar.
   Floors that stay: restricted questions never match, however similar; a choice control is filled only when the answer equals one option
   exactly; `ai_generated` or unverified answers are never used; nothing is saved to the profile without the user ticking "save".
   This narrows invariant 2 for saved answers only; every other value still needs approval before filling.

**Not authorized by this proposal:** account creation or sign-in automation, credential or OTP handling, CAPTCHA bypass,
clicking any Workday navigation or submit control, bulk or concurrent runs, persisted browser sessions, LLMs, new frameworks
or dependencies, other ATS providers (Lever, iCIMS, etc.), and repeatable work-history / education sections (deferred
until the single-value pages work). Greenhouse behavior must not change; the full V1 regression must keep passing.

**Milestones:** proposed as Milestones 12–16 in `task_plan.md`, each needing its own authorization and acceptance per §11.

**Approval (2026-11-22).** The user's instruction "Start with V2 Milestone 12" is recorded as approval of this proposal (items 1-7) and authorization of **Milestone 12 only** (supervised, read-only Workday reconnaissance). Milestones 13-17 each still need their own authorization. Until a later milestone is authorized no Workday code exists in `app/`; the Milestone 12 reconnaissance script is a supervised tool in `.tmp/` that never clicks, types or navigates after opening one URL.

---

## 17. Amendment — Restricted-question list switched off (user decision 2026-11-22)

**Milestone 12 status, 2026-11-23:** the user accepted M12.2's facts and five
sanitized fixtures, then accepted M12.3 and Milestone 12 overall, with all
documented evidence gaps retained. The accepted SOP is `architecture/workday.md`.
This does not authorize M13–M17, verify missing Workday behavior, or change runtime rules. The section 17 decision
below remains current and takes precedence over older question-category wording
in the section 16 proposal.

The user decided the restricted list should hold only a handful of categories and asked to switch it off until they rewrite and reactivate it. The question categories of the §6/Milestone 6 restricted registry (work authorization, sponsorship, citizenship, demographics, disability, veteran, EEO and other protected information) are dormant behind `RESTRICTED_QUESTIONS_ENABLED = False`. Such questions are now answered only from the user's verified saved answers or approved manual input, never inferred (invariant 1 unchanged). **Not changed:** the credential rule and invariants 8 and 9 (passwords, OTPs and sign-in fields are never mapped, typed or stored); forbidden mapping sources; approval before filling (invariant 2); the Milestone 9 submission rules.
