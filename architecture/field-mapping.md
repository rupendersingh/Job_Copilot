# Field Mapping SOP (Milestone 6)

User amendment, 2026-11-26: optional `location.address_line1/2/3` and `postal_code`
now map the exact observed Address Line 1/2/3 and Postal Code text labels. Missing
facts yield `missing_value`; they are no longer schema gaps. Local names,
preferred name and phone extension remain schema gaps. The observed question
`What are your salary expectations?` aliases the existing salary preference;
text/textarea controls are eligible. Current salary and relocation can use
explicit source-derived exact reusable answers under the existing provenance,
control compatibility and approval rules. Unsupported Workday widgets stay manual.
Source enrichment preserves existing facts/answers, excludes credentials, retains unknown/AI provenance as unverified, and treats source instructions as inert data. The source is read-only. See the profile service and data contracts.

M14 extension (authorized 2026-11-25): the verified Workday label `Given Name(s)`
is an exact alias for the explicit `personal_information.first_name` fact. Existing
Family Name/Email/Phone Number/City aliases are reused. Supplied optional address and postal fields also map through exact aliases. Local names and phone extension remain schema gaps and are never derived. Unsupported discovery controls
remain unsupported even with a matching profile value. The shared mapper follows
the current BLAST §17 category switch and credential rules. Per-page review and
live structure binding are described in `workday.md` and `review-and-approval.md`.

## Goal and scope

Given a transient `DiscoveryReport` (Milestone 5) and the validated
`CandidateProfile` (Milestone 4), deterministically **propose** which profile
fact could answer each discovered field, and say plainly what cannot be mapped
and why. The result is a transient `MappingReport`.

A proposal is not approval. This milestone never fills, clicks, uploads,
focuses, or otherwise touches a browser, and it never writes anything.

Out of scope: filling, browser interaction, resume upload, LLM or fuzzy
matching, generating answers, editing the profile, approval or review actions
(implemented separately in Milestone 7; see `architecture/review-and-approval.md`), persistence, combobox and date-year handling.

## Preconditions

- A `DiscoveryReport` that validates against its Pydantic contract.
- A `CandidateProfile` loaded through `ProfileService.load` (validated). The
  mapper accepts only a `CandidateProfile` instance and a `DiscoveryReport`
  instance; anything else raises `MappingInputError`.
- No browser is open or needed.

## Module layout (`app/field_mapping/`)

| Module | Responsibility |
|---|---|
| `models.py` | `MappingReport`, `FieldMappingResult`, `MappingIssue`, enums, invariant validators. |
| `normalizer.py` | `normalize_label`: Unicode NFKC, casefold, strip a trailing `(optional)`/`(required)`, non-alphanumerics to single spaces. |
| `aliases.py` | Controlled alias registry (`TARGETS`), schema-gap labels, registry self-validation at import. |
| `safety_rules.py` | Restricted-field registry and `classify_restricted`; list of profile paths that may never be a mapping source. |
| `mapper.py` | `map_fields(report, profile)`: pure, no I/O, no logging, no browser. |
| `service.py` | `FieldMappingService`: loads the profile through `ProfileService`, calls the mapper, withholds profile error details. |

`POST /field-mappings` in `app/main.py` is the API trigger. There is no GET
endpoint because nothing is stored.

## Inputs and output contract

Input A: `DiscoveryReport` (`discovery_id`, `fields[]` with `field_id`, `label`,
`control_type`, `required`, `discovery_status`, `sensitive`, `options`,
`issues`). Input B: `CandidateProfile`. The browser page is never re-read.

Output `MappingReport`:

```json
{
  "mapping_id": "mapping_<32 hex>",
  "discovery_id": "discovery_<32 hex>",
  "mapped_at": "2026-11-09T00:00:00Z",
  "mapping_status": "partial",
  "profile_version": 1,
  "results": [ { "...one per discovered field..." } ],
  "issues": [],
  "summary": {"matched": 0, "manual_required": 0, "unmapped": 0, "restricted": 0,
              "unsupported": 0, "informational": 0, "required_unresolved": 0}
}
```

`FieldMappingResult`: `discovery_id`, `field_id`, `field_label`, `control_type`,
`required_status`, `mapping_status`, `candidate_source_path`, `proposed_value`,
`value_kind`, `confidence`, `match_basis`, `normalized_label`, `target_id`,
`explanation`, `safety_classification`, `restricted_category`,
`manual_required`, `issues[]`.

Enumerations:

- `mapping_status`: `matched`, `manual_required`, `unmapped`, `restricted`,
  `unsupported`, `informational`. `informational` was added because Milestone 5
  reports hidden inputs, buttons, and CAPTCHA response fields that are not
  questions; they are still listed, never dropped.
- `confidence`: `high`, `medium`, `none`.
- `match_basis`: `canonical_label`, `approved_alias`, `reusable_answer`, `none`.
- `safety_classification`: `standard`, `restricted`, `informational`.
- `restricted_category`: `credential`, `citizenship_immigration`,
  `work_authorization`, `sponsorship`, `race_ethnicity`, `gender`,
  `disability`, `veteran`, `other_protected`.
- `value_kind`: `text`, `option_label`, `artifact_reference`.
- Report `mapping_status`: `complete` (every answerable field matched),
  `partial`, or `blocked` (the discovery was `blocked` or `failed`).

Model invariants (enforced by validators, so they cannot be violated by code):
a `proposed_value` exists only on `matched` results and is never blank; every
`matched` result has a source path, a non-`none` confidence, and
`manual_required = false`; every other answerable result has confidence `none`,
no proposed value, and `manual_required = true`.

## Mapping algorithm

Every discovered field gets exactly one result. Checks run in this order and
the first that applies decides the status:

1. **Informational** (Milestone 5 `informational`): status `informational`.
2. **Restricted**: Milestone 5 `restricted` or `sensitive`, or the restricted
   registry matches the label, HTML `name`, or `id` (and, for demographic
   categories only, the option labels). Status `restricted`, category set.
   Checked before control type, so a text input or a combobox cannot override it.
3. **Unsupported**: Milestone 5 `unsupported`, or control type `combobox`,
   `unsupported`, `hidden`, `button`. Status `unsupported`, manual.
4. **Missing label**: no label or an empty normalized label: `manual_required`.
5. **Discovery ambiguity**: Milestone 5 `ambiguous` (duplicate label, weak label,
   not visible, disabled, no options, etc.): `manual_required`.
6. **Duplicate label** (mapper-level, normalized): `manual_required`.
7. **Schema gap**: Preferred First Name, Preferred Name (the profile has no preferred-name field). `manual_required`.
   *Changed 2026-11-17 (user decision):* First Name / Given Name / Legal First Name and Last Name / Family Name /
   Surname / Legal Last Name now map through the alias registry to `personal_information.first_name` and
   `personal_information.last_name`. When those profile fields are empty the field is `manual_required`; the name is
   never split from `full_name`.
8. **Alias registry lookup** by exact normalized label (canonical or approved
   alias). A hit yields a target; otherwise go to step 9.
   - Resolve the value: missing, blank, or ambiguous source: `manual_required`
     (confidence `none`, no proposed value).
   - Check control compatibility: incompatible: `manual_required`.
   - Choice controls (`select`, `radio_group`): the value must equal, after
     normalization, exactly one enabled non-placeholder option; the proposed
     value is that option's label. No match: `manual_required`.
   - Otherwise `matched`.
9. **Reusable answer lookup**: a profile answer whose normalized `question`
   equals the normalized label. Only `verification_status = verified` answers
   that are not `ai_generated` are usable. A match with only unverified answers:
   `manual_required` (`unverified_answer`), and the answer text is not echoed.
   Differing verified answers for one question: `manual_required` (ambiguous).
   Same control-compatibility rules as step 8 (text, textarea, or an exact option).
10. Nothing matched: `unmapped` (manual).

No semantic guessing, no substring matching, no edit-distance matching.

## Alias registry

Only exact normalized equality counts. Each target lists its canonical labels,
approved aliases, compatible controls, and real profile source.

| Target | Profile source | Canonical | Approved aliases | Controls |
|---|---|---|---|---|
| `full_name` | `personal_information.full_name` | full name | name, your name | text |
| `email` | `personal_information.email` | email | email address, e mail, e mail address | email, text |
| `phone` | `personal_information.phone` | phone | phone number, telephone, telephone number, mobile, mobile number | tel, text |
| `city` | `location.city` | city | current city, city of residence | text |
| `region` | `location.region` | region | state, province, state province, state or province | text, select*, radio* |
| `country` | `location.country` | country | country of residence, current country | text, select*, radio* |
| `salary_expectations` | `application_preferences.salary_expectations` | salary expectations | desired salary, expected salary, salary expectation, salary requirements | text |
| `notice_period` | `application_preferences.notice_period` | notice period | current notice period | text, select*, radio* |
| `linkedin` | `online_profiles[i].url` where entry label is `linkedin` | linkedin profile | linkedin, linkedin url, linkedin profile url | url, text |
| `github` | `online_profiles[i].url` where entry label is `github` | github profile | github, github url, github profile url | url, text |
| `portfolio` | `online_profiles[i].url` where entry label is `portfolio` | portfolio | portfolio website, portfolio url, portfolio link | url, text |
| `website` | `online_profiles[i].url` where entry label is `website` or `personal website` | website | personal website, website url | url, text |
| `resume` | `resume_references[0]` (label as artifact reference) | resume, cv, resume cv | curriculum vitae | file |

`*` choice controls require an exact option match. Registry rules: a normalized
label belongs to at most one target; no target may use a restricted source;
both are checked when the module is imported and by tests.

Profile paths that are **never** a mapping source:
`application_preferences.work_authorization`,
`application_preferences.requires_sponsorship`. Other profile facts with no
registry entry (for example `willing_to_relocate`, employment history,
education, skills, summary) are not mapped in this milestone.

Online profiles are selected by the entry's exact normalized `label`. Zero
entries: missing value. More than one entry with different URLs: ambiguous,
manual. URLs are proposed in Pydantic's canonical string form.

## Restricted-field rules

> **Switch (user decision 2026-11-22):** `safety_rules.RESTRICTED_QUESTIONS_ENABLED = False` as shipped. While it is off, only the credential rule (password, passcode, OTP, verification code, sign-in fields) is active; every other category below is dormant and those questions go through the normal rules (aliases, verified reusable answers, else manual/unmapped). Nothing is guessed: without a matching verified saved answer the question stays manual. `application_preferences.work_authorization` / `requires_sponsorship` remain forbidden sources. The switch is part of the mapping-rules version, so toggling it invalidates open reviews. The user will rewrite the list and reactivate it. Tests run with the full list on (`tests/conftest.py`) except `tests/test_restricted_switch.py`, which tests the shipped setting.

Never mapped, regardless of control type, alias, or profile content:
credentials and authentication (password, passcode, passphrase, username,
login, OTP, one-time or verification code, 2FA), citizenship and immigration
(citizenship, nationality, visa, green card, permanent resident), work
authorization, sponsorship, race and ethnicity, gender and sexual orientation
and pronouns, disability, veteran and military status, and other protected or
equal-employment information (EEO, voluntary self-identification, religion,
marital status, date of birth, age, criminal record, pregnancy, national origin).

The registry is deliberately broad: a false positive costs a manual answer, a
false negative could put protected data in a form. Explicitly supplied profile
facts (such as `work_authorization`) never authorize a mapping.

## Confidence rules

Confidence reflects deterministic evidence, not a probability.

| Situation | Confidence |
|---|---|
| Exact canonical label, compatible control, valid non-blank value | `high` |
| Exact approved alias, compatible control, valid non-blank value | `medium` |
| Exact question match with a verified reusable answer, compatible control | `high` |
| Anything not `matched` (missing value, restricted, unsupported, ambiguous, unmapped) | `none` |

## Unsupported controls

Comboboxes, date-year inputs, custom ARIA widgets, and other Milestone 5
`unsupported` controls stay manual with no proposed value, even when the label
would otherwise map. File controls are mapped only for a resume reference; the
mapping names a reference and never triggers an upload.

## Transient data handling

- `MappingReport` is built in memory, returned to the caller, and discarded.
- The package writes no files, uses no SQLite, makes no browser or network
  calls, and has no logging. Proposed values are never logged.
- The profile is read once through `ProfileService.load` and never modified.
- Profile loading failures return a generic message; pydantic error text can echo
  candidate values, so details are withheld.
- Reusable answer text is never copied into explanations or issues.

## Failure, retry, and handoff

- Discovery `blocked` or `failed`: `mapping_status` is `blocked`; no field is mapped.
- Missing profile file: API 404. Unreadable or invalid profile: API 409 with a
  generic message. Malformed discovery body: FastAPI 422.
- Nothing is retried; mapping is deterministic and side-effect free.

## Tests and acceptance criteria

`tests/test_field_mapping.py` covers: exact, alias, and normalization matching;
compatible and incompatible controls; missing, null, and blank values;
unsupported controls; credential, work-authorization, sponsorship, and
demographic/EEO restrictions (including the Website Password regression and
alias-cannot-override); unverified and verified reusable answers; resume
reference without upload; duplicate and ambiguous labels; unknown fields;
explanations, evidence, and confidence; transience; no profile, SQLite, or file
modification; no browser use (static import check); malformed inputs; and the
API endpoint.

Acceptance: every discovered field has an explicit mapping status; no value is
silently guessed; the full suite passes.

## Downstream use: Milestone 7 review

Milestone 7 consumes a `MappingReport` without changing this milestone's behaviour or endpoint. Only `matched` results are
eligible for a user decision; `manual_required`, `unmapped`, `unsupported`, `restricted`, and `informational` results are
shown with their explanations and cannot be approved. The review layer re-runs `map_fields` itself, fingerprints the rules
(alias registry, schema-gap labels, restricted rules, forbidden sources), and invalidates a review if any of them or any
result changes. Editing the alias registry or restricted rules therefore invalidates outstanding approvals by design.

## Known limitations

- First and last name map only from `personal_information.first_name` / `last_name`; they are never derived from
  `full_name`. Preferred-name fields stay manual.
- Choice controls need an exact option match; there is no synonym matching.
- Comboboxes (including most Greenhouse country and phone widgets) are manual.
- `willing_to_relocate`, employment history, education, skills, certifications,
  and the summary are not mapped.
- A lone checkbox labelled only "Yes" is `unmapped` because its question text is
  not in its label evidence.
- Resume references are validated by the profile model only; file existence is
  checked during execution/upload preview (M8 or Workday M15), not by review alone.
- The restricted registry is label-based and cannot catch a sensitive question
  whose label gives no hint; Milestone 7 human review is the backstop.
