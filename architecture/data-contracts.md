# Data Contracts

## Implemented contracts

**Workday control contracts:** recognized
Workday controls reuse existing discovery types with provider-specific `html_type`
markers: `workday-phone-type` / `select`, `workday-full-date` / `text`, and
`workday-resume` / `file`. Full-date approval is a validated ISO YYYY-MM-DD string;
the three segments are one field. Unknown/partial date groups stay unsupported.
My Experience discovery makes all non-resume answer fields unsupported.
`POST /discovery-browser/upload-preview` accepts only a completed `review_id`
and returns a no-store filename/destination confirmation page. Fill additionally
accepts `confirm_upload=yes`, default false, and requires the same unchanged
previewed file. No client path, selector or fill value is accepted. Transient
results still contain no candidate values or filenames. See [Workday SOP](workday.md)
for live versus fixture verification limits.

These are the approved contracts from `BLAST.md`. Unknown values stay `null`; unstructured dictionaries are not the intended long-term boundary contract.

| Contract | Status | Pydantic model |
|---|---|---|
| Workday current-page fill results | Implemented, transient; live limits in Workday SOP | `app.form_discovery.workday_fill.WorkdayFieldResult`, `WorkdayFillResult` |
| Job record | Implemented (Milestone 3) | `app.job_intelligence.models.JobRecord` |
| Candidate profile | Implemented (Milestone 4) | `app.candidate_profile.models.CandidateProfile` |
| Discovered form field / discovery report | Implemented, transient (Milestone 5) | `app.form_discovery.models.DiscoveredField`, `DiscoveryReport` |
| Current-page discovery | Implemented, transient (Milestone 13) | `app.form_discovery.current_page.DiscoveryBrowserRequest`, `CurrentPageReport` (provider plus existing report; no values, no persistence) |
| Field mapping proposal / mapping report | Implemented, transient (Milestone 6) | `app.field_mapping.models.FieldMappingResult`, `MappingReport` |
| Review decision / approval artifact | Implemented, transient (Milestone 7) | `app.mapping_review.models.DecisionRecord`, `ApprovalArtifact`, `ReviewView` |
| Execution preview / per-field results | Implemented, transient (Milestone 8) | `app.application_execution.models.ExecutionView`, `ExecutionPreview`, `FieldResult` |
| Workday session/event | Implemented, persisted (M16) | `app.application_tracking.workday.WorkdayEvent`; `WorkdayTracking` in `repository.py` returns row dictionaries |
| Application run / run event | Implemented, persisted (Milestone 10) | `app.application_tracking.models.RunRecord`, `RunEvent`, views `RunSummary`, `RunDetail`, `HistoryView`; input `UserReportRequest` |

`WorkdayFillResult` has `status`, `fields` and `manual_count`. Each
`WorkdayFieldResult` has `label`, `status` and `reason`. These contain no approved
or actual values and are not persisted. Overall results are `verified`, `partial`
or `stopped`; `verified` covers approved writes only. Skipped/unattempted or
unverified fields remain visible. The existing signed approval model is reused.

Original conceptual examples are retained in the [archive](../docs/archive/2026-11-29-before-cleanup/architecture/data-contracts.md), not as active schemas.

## Milestone 3 job-intelligence extension

The implemented `JobRecord` keeps every conceptual field and adds explicit
extraction fields. The complete implemented shape is:

```json
{
  "job_id": "job_<uuid>",
  "source_url": "https://jobs.example.com/role",
  "ats": null,
  "company": null,
  "title": null,
  "location": null,
  "description_text": null,
  "requirements": [],
  "experience_requirements": [],
  "required_skills": [],
  "responsibilities": [],
  "employment_type": null,
  "extracted_at": "2026-11-08T00:00:00Z",
  "extraction_status": "partial",
  "extraction_issues": [
    {"field": "company", "reason": "not_found"}
  ]
}
```

- `ats` is `"greenhouse"` only when the source URL contains `greenhouse.io`; otherwise it is `null` (not inferred).
- `description_text` is the text of the page's `<main>` element, or of an element whose class or id contains `description`.
- `requirements` is the de-duplicated union of `experience_requirements` and `required_skills`.
- `extracted_at` is required (UTC). A record is created only after an extraction attempt, so the conceptual `"pending"` status is not used.
- Issue `reason` is one of `not_found`, `ambiguous`, or `malformed_content`.

`extraction_status` is one of `complete`, `partial`, or `failed`. A missing or
ambiguous requested field is retained as an `extraction_issues` entry; scalar
fields remain `null` and list fields remain empty. Raw page HTML is transient
input and is never stored in SQLite.

## Candidate profile (implemented in Milestone 4)

User-authorized extension, 2026-11-26: `Location` adds optional text fields
`address_line1`, `address_line2`, `address_line3`, `postal_code`, default null.
Postal codes remain strings to preserve leading zeros. Profile version remains 1;
old profiles load unchanged. No arbitrary extra keys are accepted. Source-derived
answers use the existing ReusableAnswer provenance/verification contract. Source
address numbers are not silently coerced. Enrichment returns validated merge
changes and non-sensitive counts; ProfileService performs the atomic save.

```yaml
profile_version: 1
personal_information:
  full_name: null
  email: null
  phone: null
location:
  city: null
  region: null
  country: null
professional_summary: null
employment_history: []
education: []
skills: []
certifications: []
online_profiles: []
resume_references: []
reusable_answers: []
application_preferences: {}
```

Rules:

- The YAML structure is the local source of truth. `app.candidate_profile.models.CandidateProfile` validates it at the file boundary; version `1` is the only supported profile version.
- `personal_information`, `location`, `professional_summary`, `employment_history`, `education`, `skills`, `certifications`, `online_profiles`, `resume_references`, `reusable_answers`, and `application_preferences` are the supported top-level profile sections.
- All top-level sections and `profile_version` are required. Their inner candidate facts are deliberately optional where the approved example uses `null`; absence remains visible and is never replaced with a guessed value.
- Employment entries require an employer, title, and valid start date; education entries require an institution and qualification; skills require a name; online profiles require a label and HTTP(S) URL; resume references require a label and local path. Optional date ranges must be chronological.
- Each factual value must be user-supplied or explicitly user-verified. A reusable or drafted answer carries `provenance` (`user_supplied`, `user_verified`, or `ai_generated`) and `verification_status` (`verified` or `unverified`). `ai_generated` content must remain `unverified`; after explicit user approval it is recorded as `user_verified`, not silently promoted.
- Resume references identify local user files. They are not embedded in the profile and are excluded from version control.
- Never infer dates, titles, degrees, certifications, compensation, notice period, authorization, experience duration, protected/demographic information, or credentials.
- Unknown fields are rejected.

### Local profile operations

- `ProfileService.load(path)` reads YAML with `safe_load`, requires one mapping document, and returns a fully validated `CandidateProfile`. Missing files, malformed YAML, and contract failures are distinct explicit errors.
- `ProfileService.save(path, profile)` serializes only a validated profile and replaces the target atomically. It never writes partial YAML.
- `ProfileService.update(path, changes)` first loads the existing valid profile, deep-merges explicit mapping changes, validates the result, and only then saves it. Untouched fields are preserved; invalid changes leave the original file intact.
- `candidate_data/profile.example.yaml` is a schema-only template. The local private path is `candidate_data/profile.yaml`; real profiles and `candidate_data/resumes/` are ignored by version control.
- This component does not expose an HTTP endpoint, call an LLM, map fields, rewrite resumes, inspect ATS forms, or submit applications.

## Retention contract

| Data category | Retention rule |
|---|---|
| Candidate profile and resumes | Retain until explicitly deleted by the user. |
| Application history | Retain until manually deleted by the user. |
| Screenshots and evidence | Delete after 30 days. |
| Logs | Delete after 30 days. |
| Successful-run temporary files | Delete after successful processing. |
| Failed-run temporary files | Delete after 7 days. |
| Cookies, passwords, OTPs, authentication sessions | Never persist. |

All private data remains local and is excluded from version control. No automatic cleanup job is implemented. This policy also covers development/reconnaissance artifacts; the project owner or a separately authorized cleanup task performs manual deletion.

## Milestone 5 discovery report (implemented, transient)

**Approved decision (2026-11-09):** discovery results are transient. They are
held in memory for the active request only and are never written to SQLite,
JSON/YAML files, logs, or screenshots. Identifiers are temporary:
`discovery_<uuid4 hex>` and `field_<discovery_id>_<sequence>`. They are unique
only within one discovery. Persisted run/event metadata is documented under M10 and M16 below; discovery reports themselves remain transient.

```json
{
  "discovery_id": "discovery_<32 hex>",
  "requested_url": "https://job-boards.greenhouse.io/<board>/jobs/<id>",
  "final_url": "https://job-boards.greenhouse.io/<board>/jobs/<id>",
  "page_title": "Job Application for ...",
  "discovered_at": "2026-11-09T00:00:00Z",
  "discovery_status": "partial",
  "fields": [
    {
      "field_id": "field_discovery_<32 hex>_2",
      "sequence": 2,
      "control_type": "text",
      "html_type": "text",
      "label": "First Name",
      "label_source": "aria_label",
      "name": null,
      "element_id": "first_name",
      "form_index": 0,
      "required": "required",
      "required_evidence": "aria_required",
      "options": [],
      "multiple": false,
      "accept": null,
      "visible": true,
      "disabled": false,
      "discovery_status": "supported",
      "sensitive": false,
      "issues": []
    }
  ],
  "issues": [{"code": "captcha_present_invisible", "severity": "warning", "message": "..."}],
  "summary": {"supported": 12, "ambiguous": 0, "unsupported": 8, "informational": 21, "restricted": 0}
}
```

Enumerations:

- `discovery_status`: `complete`, `partial`, `blocked` (a gate was found; `fields` is empty), or `failed`.
- `control_type`: `text`, `email`, `tel`, `url`, `textarea`, `select`,
  `checkbox`, `checkbox_group`, `radio_group`, `file`, `hidden`, `button`,
  `combobox`, or `unsupported`.
- `label_source`: `aria_labelledby`, `aria_label`, `label_for`, `label_wrap`,
  `fieldset_legend`, `content`, `title`, `placeholder`, or `none`.
- `required`: `required`, `optional`, `visually_indicated` (asterisk only, not
  treated as required), or `unknown`.
  `required_evidence`: `required_attribute`, `aria_required`,
  `aria_required_false`, `optional_label`, `visual_marker`, or `none`.
- Field `discovery_status`: `supported`, `ambiguous`, `unsupported`,
  `informational`, or `restricted`. It describes whether the control was
  identified reliably, not whether V1 can fill it. `restricted` (added
  2026-11-09) marks a credential-like field (`sensitive: true`, issue
  `credential_field`). Downstream milestones must never map or fill a
  `sensitive` or `restricted` field.
- `options[]`: `{label, is_placeholder, disabled}`, for select, radio-group,
  and checkbox-group fields.
- Field issue codes: `missing_label`, `weak_label_source`, `duplicate_label`,
  `not_visible`, `disabled`, `required_state_unknown`,
  `required_visually_indicated`, `unsupported_control_type`, `custom_control`,
  `options_not_accessible`, `no_options`, `duplicate_option_label`,
  `unnamed_radio`, `aria_hidden_helper`, `captcha_response_field`, and
  `credential_field`.
- Page issue codes and severities:
  - `blocking`: `captcha_challenge`, `password_field`, `otp_field`, `login_required`, `unexpected_redirect`.
  - `error`: `no_form_controls`, `navigation_failed`, `browser_error`, `inspection_failed`.
  - `warning`: `captcha_present_invisible`, `no_form_element`, `multiple_forms`, `iframes_not_inspected`.

Differences from the conceptual §5.3 contract:

- `current_value` is intentionally **omitted**. Milestone 5 never reads control
  values; write read-back belongs to Greenhouse M8 or Workday M15 execution.
- `discovery_status` uses `supported`, `ambiguous`, `unsupported`,
  `informational`, and `restricted` instead of the single example value `supported`.
- `sensitive` is added: true for credential-like fields, whose value is never read.
- `name` is the HTML `name` attribute. Greenhouse often omits it, so `element_id` is also recorded.

Input contract: `DiscoveryRequest(application_url)` requires an absolute
HTTP(S) URL on `greenhouse.io` or one of its subdomains.

The raw browser evidence contract is `RawPageScan` / `RawControl`. It is
internal, contains no control values, hidden-input values, or iframe URLs, and
is discarded after the report is built.

## Milestone 6 mapping report (implemented, transient)

Full algorithm, alias registry, restricted-field rules, and confidence rules are in `architecture/field-mapping.md`. The report is built in memory for one request and is never written to SQLite, files, logs, or the profile. Identifier: `mapping_<uuid4 hex>`. Input: a validated `DiscoveryReport` plus the profile loaded through `ProfileService`. Trigger: `POST /field-mappings` (body = a `DiscoveryReport`; 404 no profile, 409 unusable profile with details withheld, 422 malformed body). No GET endpoint.

```json
{
  "mapping_id": "mapping_<32 hex>",
  "discovery_id": "discovery_<32 hex>",
  "mapped_at": "2026-11-09T00:00:00Z",
  "mapping_status": "partial",
  "profile_version": 1,
  "results": [
    {
      "discovery_id": "discovery_<32 hex>",
      "field_id": "field_discovery_<32 hex>_2",
      "field_label": "Email",
      "control_type": "email",
      "required_status": "required",
      "mapping_status": "matched",
      "candidate_source_path": "personal_information.email",
      "proposed_value": "alex@example.test",
      "value_kind": "text",
      "confidence": "high",
      "match_basis": "canonical_label",
      "normalized_label": "email",
      "target_id": "email",
      "explanation": "Normalized label 'email' is an exact canonical label for email address; source personal_information.email; control 'email' is compatible.",
      "safety_classification": "standard",
      "restricted_category": null,
      "manual_required": false,
      "issues": []
    }
  ],
  "issues": [],
  "summary": {"matched": 1, "manual_required": 0, "unmapped": 0, "restricted": 0,
              "unsupported": 0, "informational": 0, "required_unresolved": 0}
}
```

Enumerations: `mapping_status` = `matched`, `manual_required`, `unmapped`, `restricted`, `unsupported`, `informational`; `confidence` = `high`, `medium`, `none`; `match_basis` = `canonical_label`, `approved_alias`, `reusable_answer`, `none`; `safety_classification` = `standard`, `restricted`, `informational`; `restricted_category` = `credential`, `citizenship_immigration`, `work_authorization`, `sponsorship`, `race_ethnicity`, `gender`, `disability`, `veteran`, `other_protected`; `value_kind` = `text`, `option_label`, `artifact_reference`; report `mapping_status` = `complete`, `partial`, `blocked`.

Enforced invariants: `proposed_value` exists only on `matched` results and is never blank; `matched` requires a source path, non-`none` confidence and match basis, standard safety, and `manual_required = false`; every other answerable result has confidence `none` and `manual_required = true`; `restricted` status and classification agree and carry a category.

Differences from the conceptual §5.4: `ambiguous` is not a status (ambiguous discovery, duplicate labels, and conflicting sources are `manual_required`); `restricted`, `manual_required`, and `informational` were added; `approval_status`/`approved_value` are absent because approval is Milestone 7; `confidence` is an evidence-based enum rather than a number.

## Milestone 7 review and approval contracts (implemented, transient)

Full lifecycle, integrity mechanism, invalidation rules, and limits are in `architecture/review-and-approval.md`. All models reject unknown keys. Nothing here is persisted: review state lives in server memory (TTL 60 minutes, wiped on expiry or invalidation) and is lost on restart.

- **`DecisionRequest`** (client input): `action` = `approve | reject | correct | manual | reopen`; `value` only with `correct`. No status, confidence, or approval flag is accepted from a client.
- **`DecisionRecord`** (server-held): `review_id`, `discovery_id`, `field_id`, `decision` (`approved | rejected | user_corrected | manual`), `original_result` (the full Milestone 6 `FieldMappingResult`) and `original_result_digest`, `candidate_source_path`, `approved_value`, `value_source` (`candidate_profile | user_provided_for_this_application`), `profile_fingerprint`, `mapping_rules_version`, `snapshot_digest`, `decided_at`.
- **`ReviewView`**: `review_id` (`review_<uuid hex>`), `discovery_id`, `mapping_status`, `review_status` (`pending | partially_reviewed | complete | invalidated | expired`), `invalidation_reason` (`superseded | profile_changed | profile_unavailable | mapping_rules_changed | mapping_changed`), `created_at`, `expires_at`, `snapshot_digest`, `summary`, `fields[]`, `approval`.
- **`FieldReview`**: field id, label, control type, required status, `review_status` (`pending | approved | user_corrected | rejected | manual_chosen | manual_required | unmapped | unsupported | restricted | informational`), page `group`, proposed value (always `null` for restricted fields), source path, match basis, confidence, safety classification, restricted category, explanation, issue codes, option labels, approved value and source, `allowed_actions`, `decided_at`.
- **`ReviewSummary`**: `total_fields`, `eligible`, `approved`, `corrected`, `rejected`, `manual_chosen`, `pending`, `manual_required`, `unmapped`, `unsupported`, `restricted`, `informational`, `ready_to_complete`.
- **`ApprovalArtifact`**: `artifact_version` (1), `review_id`, `discovery_id`, `snapshot_digest`, `profile_fingerprint`, `mapping_rules_version`, `completed_at`, `expires_at`, `total_fields`, `approved_fields[]` (field id, label, control type, `approved | user_corrected`, `approved_value`, `value_source`, `candidate_source_path`, `result_digest`, `decided_at`), `not_approved_fields[]` (field id, label, control type, `reason`; no values), `token`.
- **`token`**: `"v1." + HMAC-SHA256(per-process random key, canonical JSON of every other artifact field)`.
- **`VerificationResult`**: `valid`, `reason` (`valid | token_invalid | unknown_review | expired | not_complete | invalidated`), ids, `checked_at`. Failures are HTTP errors with `{"valid": false, "reason": ...}`.

Relationship to BLAST.md 5.4: `approval_status` values `approved`, `rejected`, `user_corrected` are used as decision kinds; `pending` is a field review status; `manual` was added. A user correction is the approved value for this application only and never rewrites the profile.

## Milestone 8 execution contracts (implemented, transient)

Full lifecycle and rules are in `architecture/application-execution.md`. Models reject unknown keys. Nothing is persisted: operations live in server memory (last 5 remembered) and results carry **no candidate values and no file paths**.

- **Input:** an `ApprovalArtifact` (unchanged Milestone 7 contract) or a completed review id whose own artifact the server looks up. **`ConfirmRequest`:** `confirm_fill` and `confirm_upload`, both default `false`. No status, selector, value, or approval flag is accepted from a client.
- **`ExecutionView`:** `execution_id` (`execution_<uuid hex>`), `state` (`approval_check | page_verification | preview_pending | awaiting_execution_confirmation | filling | verification | completed | partial | blocked | failed | cancelled`), `review_id`, `discovery_id`, timestamps, `message`, `blocked_reasons[]` (stable codes), `preview`, `results[]`, `summary`, `all_attempted_verified`, `browser_open`, and a fixed `submission` notice.
- **`ExecutionPreview`:** `job_title`, `company`, `page_title`, `application_url` (no query), `approval_status` (`valid`), `eligible_fields`, `will_fill[]` (field id, label, control type, action, and for an upload only the filename), `skipped[]`, `manual_fields[]`, `restricted_fields[]`, `preexisting_warnings[]`, `upload` (field id, destination label, filename, `confirmed`), `page_fingerprint`.
- **`FieldResult`:** `field_id` (the **approved** field id, which is stable; live ids are run-specific), `label`, `control_type`, `status` (`filled_verified | skipped | preexisting_value_requires_review | manual_required | unsupported | restricted | failed | verification_mismatch | not_attempted`), `reason` (code), `attempted`.
- **`ExecutionSummary`:** counts per status plus `attempted`.
- **Reason codes** include: `rejected_by_user`, `manual_chosen_by_user`, `manual_required`, `unmapped`, `unsupported_control`, `restricted_field`, `preexisting_value`, `locator_missing`, `locator_not_unique`, `no_stable_locator`, `not_visible`, `not_enabled`, `value_invalid`, `option_unavailable`, `control_incompatible`, `upload_not_confirmed`, `upload_unsupported`, `resume_*`, `fill_error`, `readback_mismatch`, `page_changed`, `changed_since_preview`, `stopped_after_failure`, `cancelled`.
- **Block reasons** (`blocked_reasons`): approval (`token_invalid | unknown_review | expired | invalidated | not_complete | approval_changed`), gates (`captcha_challenge | password_field | otp_field | login_required | unexpected_redirect | redirect_host_not_allowed`), identity (`host_changed | path_changed | title_changed`), structure (`approved_field_missing | approved_field_changed | approved_field_ambiguous | approved_field_restricted | fields_added | fields_removed`), `page_changed_since_preview`, `browser_error`, `superseded`.
- **Structural signature** (internal, hashed with canonical JSON and SHA-256): control type, html type, label and label source, name, element id, form index, required state and evidence, options, multiple, accept, visibility, disabled, discovery status, sensitive flag, issue codes. `field_id` and `sequence` are excluded.

## Milestone 9 submission contracts (implemented; outcome rows persisted)

`ConfirmSubmissionRequest` (every flag defaults to refusal): `confirm_reviewed`, `confirm_target_correct`, `confirm_submit`
(booleans), `binding_digest` (from the preview), `attested_manual_fields[]` (stable keys of required fields the user completed).
`SubmissionPreview`: `company`, `job_title`, `application_url` (no query), `destination`, `form_action_host`,
`submit_control_label`, `verified_filled_count`, `resume_status`, `unresolved_required[]` (`attest_key`, `label`,
`control_type`, `reason`), `outstanding[]`, `warnings[]`, `page_fingerprint_prefix`, `binding_digest`. No candidate values, no
protected answers, no paths. `SubmissionView`: ids, `state` (`preparing | ready_for_submission | awaiting_final_confirmation |
submitting | submitted | blocked | failed_before_submission | submission_unknown | cancelled | not_submitted`), message, reason
codes, preview (only while awaiting), evidence type and reference, attempt time, `browser_open`. `ReconcileRequest`: `outcome`
(`submitted | not_submitted`), `confirm`.

Persisted table `application_submissions` (SQLite, same file as `jobs`): `submission_id`, `execution_id`, `review_id`,
`application_key` (SHA-256 of host + path), `application_url` (no query), `company`, `job_title`, `state`, `created_at`,
`updated_at`, `attempt_at`, `finished_at`, `evidence_type` (`confirmation_text | confirmation_url | user_reconciled`),
`evidence_ref` (URL without query plus signal id, or `user_report`), `reason`, `verified_filled_count`,
`manual_attested_count`. Partial UNIQUE index: one `submitting|submitted|submission_unknown` row per `application_key`.
Never stored: form values, protected answers, credentials, cookies, HTML, screenshots.

## Milestone 10 application tracking contracts (implemented; persisted)

Full lifecycle, hook behaviour and limits are in `architecture/application-tracking.md`. One run = one Milestone 8 execution
(plus the Milestone 9 reviews made from it). Technical state and the user's report are separate columns written by separate
statements; the Milestone 9 row is read by `submission_id` at view time and never copied.

Persisted table `application_runs` (SQLite, same file as `jobs` and `application_submissions`): `run_id` (`run_<uuid hex>`),
`application_key` (SHA-256 of host + path, as in Milestone 9), `application_url` (no query), `company`, `job_title` (from the
reviewed page title, else `null`), `job_id` (only when exactly one job record matches host + path), `review_id`,
`discovery_id`, `execution_id` (UNIQUE), `submission_id` (latest), `previous_run_id`, `workflow_state` (CHECK-constrained to
the run states), `last_reason`, `created_at`, `updated_at`, `user_report_status` (`not_reported | reported_submitted |
reported_not_submitted`, CHECK-constrained), `user_report_note`, `user_reported_at`.

Persisted table `application_run_events` (append-only; `run_id` is an enforced foreign key; `(run_id, sequence)` UNIQUE):
`sequence`, `kind` (`transition | user_report`), `from_state`, `to_state`, `reason`, `reference` (execution or submission id),
`note` (user report only), `occurred_at`.

Run states: `approved`, `page_verification`, `awaiting_fill_confirmation`, `filling`, `verification`, `filled`,
`partially_filled`, `blocked`, `failed`, `cancelled`, `submission_review`, `awaiting_final_confirmation`,
`submission_confirmed`, `submitted`, `submission_unknown`, `not_submitted`, `submission_blocked`, `submission_failed`,
`submission_cancelled`, `interrupted`. Legal transitions are the `TRANSITIONS` table in `app/application_tracking/models.py`
(see the SOP); `interrupted` is reachable only by restart recovery and `approved` only at run start.

Views (JSON on `GET /applications` and `GET /applications/{run_id}`): `RunSummary` (run id, company, job title, URL, job id,
timestamps, workflow state, last reason, `technical_submission` read from the Milestone 9 row — `submission_id`, `state`,
`known` (false only for `submission_unknown`), evidence type and reference, reason, attempt and finish times — or `null`,
`submission_record_missing`, `user_report_status`, `user_reported_at`, `reviewable_outcome`); `RunDetail` adds the keys,
`previous_run_id`, `user_report_note`, `terminal`, `browser_open` (this process only) and `events[]`; `HistoryView` adds
`untracked_submissions[]` (Milestone 9 rows with no run) and `tracking_error`. Input `UserReportRequest`: `status` and `note`
(at most 500 printable characters). Never stored or shown: form values, candidate data, paths, credentials, HTML.

## Workday page binding (M14)

`CurrentPageReport.page_key` is an optional fixed observed Workday step marker;
unknown/ambiguous/gated states return null. `ReviewView.page_label` is an optional
human-readable step name. Review invalidation adds `page_changed`. The existing
approval contract and HMAC stay intact; Workday's snapshot digest additionally
binds the page structure/identity hash described in `workday.md`. Page reviews remain transient; M16 persists only the separate event metadata below.


## Workday tracking contracts (M16)

`WorkdayTracking` in `app/application_tracking/repository.py` uses the existing SQLite database, with separate tables from Greenhouse. `WorkdayEvent` in `app/application_tracking/workday.py` rejects extra fields. Persistence returns row dictionaries; no typed Workday run-view model is implemented.

| Table | Columns and constraints |
|---|---|
| `workday_runs` | `run_id` UUID string primary key; `application_url` sanitized by `safe_url`; `state` CHECK-constrained to `active`, `closed`, `session_lost`, `interrupted`; UTC ISO `created_at`, `updated_at`; `user_report` CHECK-constrained to `not_reported`, `reported_submitted`, `reported_not_submitted`; nullable `reported_at` |
| `workday_page_events` | `sequence` global autoincrement primary key; enforced `run_id` foreign key; UTC ISO `occurred_at`; `state`; nullable `page_key`, `review_id`; nonnegative `verified_count`, `manual_count` validated by the event model |

Event states: `opened`, `inspection_ready`, `inspection_blocked`, `inspection_failed`, `review_ready`, `fill_started`, `fill_verified`, `fill_stopped`, `fill_uncertain`, `fill_refused`, `closed`, `session_lost`, `interrupted`. Event-state/page-key vocabulary is validated by Pydantic, not SQLite CHECK constraints. `page_key` is null or one of `applyFlowMyInfoPage`, `applyFlowMyExpPage`, `applyFlowPrimaryQuestionsPage`, `applyFlowVoluntaryDisclosuresPage`.

Appending an event updates the run and inserts the event in one transaction; only active runs accept page events. Startup appends interruption for active runs. A user report updates only `user_report` and `reported_at`; it does not append a page event, change `updated_at`/session state, or establish technical submission. There is no Workday report note or report-change history; the last report replaces the earlier one.

HTML routes: `GET /workday-applications`, `GET /workday-applications/{run_id}`, `POST /workday-applications/{run_id}/report`. POST accepts one URL-encoded `status` field only (body limit 1024 bytes), validates the three report values and rejects cross-origin requests. Success redirects 303; invalid input is 422, unknown run 404, storage failure 503. Views and redirects use `Cache-Control: no-store`; this is not a JSON API.

Only posting URL, IDs, fixed markers, event states, timestamps, counts and manual report status persist. No field labels/values, filenames, candidate data, HTML, cookies or credentials. Tracking failure is surfaced, never a reason to retry a write. See [tracking SOP](application-tracking.md#workday-session-tracking-m16).
