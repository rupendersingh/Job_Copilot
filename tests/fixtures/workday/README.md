# Workday reconnaissance evidence and synthetic fixtures (M12.2)

This is the accepted M12 observation record, not a current runtime capability or milestone-status guide. Statements such as "not observed" and "no runtime code" below describe that capture period. Current implementation and later evidence are in the [Workday SOP](../../../architecture/workday.md); current authorization is in the [task plan](../../../task_plan.md).

Status: M12.2 **ACCEPTED by the user on 2026-11-23**, including the documented
evidence gaps below. These are observations from one employer and one application,
not a Workday-wide contract or evidence of fill support. Operational procedure and
unsupported behavior are now in [the M12.3 SOP](../../../architecture/workday.md),
accepted with Milestone 12 overall on 2026-11-23. Acceptance does not resolve missing
Review DOM, gate or interaction evidence.

## Sources and provenance

Read-only captures from 2026-11-22, under the ignored directory
`.tmp/workday_recon/mavenir-20261122-210143/`:

- `01-first-application-page.json`: application chooser over the posting.
- `02-my-information.json`: My Information, after the user's manual continuation.

Both record this same query-stripped URL:
`https://mavenir.wd1.myworkdayjobs.com/Mavenir_Careers/job/Bangalore-India/Senior-Member-of-Technical-Staff---III--Testing---Validation_R0016290-1`.
The observed path did not distinguish chooser from My Information. No redirect,
login URL pattern, session-expiry behavior, or general URL rule was verified.

The second capture was corrected after selected-answer text was found in
`promptAriaInstruction`. The corrected reconnaissance script excludes instruction
and error text. The old running process must not take more snapshots. These
fixtures were written by hand from structural facts; no raw live HTML was copied.

## Observed page coverage

| Page/state | Evidence | Verified facts / remaining gaps |
|---|---|---|
| Start Your Application | Snapshot 01 | Anchors with role `button`: `autofillWithResume`, `applyManually`, `useMyLastApplication`. Posting Apply anchor: `adventureButton`. No form/password/file input/open shadow root. One iframe: host `applywithlinkedin.myworkdaygadgets.com`, title `applyWithLinkedIn`; contents uninspected. |
| My Information (1 of 5) | Snapshot 02 | `applyFlowPage`, `applyFlowMyInfoPage`, `progressBar`, active/inactive step markers. No form, password input, file input, iframe, or open shadow root. Save and Continue is a button marked `pageFooterNextButton`; no automated click. |
| My Experience | `01-my-experience.json`, fresh 2026-11-23 session | `applyFlowMyExpPage`; month/year spinbuttons, custom search/dropdown controls, repeated Add buttons, one hidden file input. Details below. No interactions verified. |
| Application Questions | `02-application-questions.json`, fresh 2026-11-23 session | `applyFlowPrimaryQuestionsPage`; custom dropdown buttons, month/day/year date segments, salary text/textarea. See details below. |
| Voluntary Disclosures | `03-voluntary-disclosures.json`, fresh 2026-11-23 session | `applyFlowVoluntaryDisclosuresPage`; two custom dropdowns, segmented date of birth, terms checkbox. See details below. |
| Review | User confirmed readiness and labels on 2026-11-23 | User reported Back and Submit, and stated no submission. No DOM capture; markup, edit controls and submission behavior unverified. |
| Sign-in / OTP / CAPTCHA / expiry | Not captured | No credential entry or gate behavior observed; absence on My Information does not establish absence elsewhere. |

My Information's existing Milestone 5 report was `partial`: 14 supported,
4 ambiguous, 1 unsupported, 12 informational; `no_form_element`. These are scanner
classifications, not verified Workday support. In particular the country-phone
search input looks like text to M5 despite belonging to a custom selection widget.

## My Information control facts

| Controls | Observed markup and required evidence |
|---|---|
| Previous worker | Radio inputs share `name=candidateIsPreviousWorker`; Yes/No labels; wrapper `formField-candidateIsPreviousWorker`. M5 classified required as visually indicated. |
| Country | Button `id=country--country`, `name=country`, `type=button`, `aria-haspopup=listbox`; wrapper `formField-country`; label `Country*`. No native required attribute or `aria-required` was recorded for this button. |
| Given / family name | Text inputs `name--legalName--firstName` / `name--legalName--lastName`; names `legalName--firstName` / `legalName--lastName`; `aria-required=true`; labels `Given Name(s)*` / `Family Name*`. |
| Local names | Text inputs with `firstNameLocal` / `lastNameLocal` suffixes, `aria-required=false`. |
| Preferred name | Checkbox `name--preferredCheck`, name `preferredCheck`, `aria-required=false`; only this unchecked/checked control's structure was captured, no state. |
| Address | Text inputs `address--addressLine1`, `address--city`, `address--postalCode`: `aria-required=true`; `address--addressLine2` / `address--addressLine3`: `aria-required=false`. Names omit `address--`. |
| Phone Device Type | Button `phoneNumber--phoneType`, name `phoneType`, `aria-haspopup=listbox`; wrapper `formField-phoneType`; label `Phone Device Type*`. No native required attribute or `aria-required` recorded. |
| Country Phone Code | Input `phoneNumber--countryPhoneCode`, no explicit type/name recorded, `aria-required=true`, `aria-invalid=false`, autocomplete off, placeholder Search. Under `multiSelectContainer` / `multiselectInputContainer`; `selectedItemList` has role listbox with a `selectedItem` role option, `promptOption`, `DELETE_charm`, and instruction/selection-label markers. Selected text deliberately omitted. This selected-item list is not evidence of available dropdown choices. |
| Phone / extension | Text inputs `phoneNumber--phoneNumber`, name `phoneNumber`, `aria-required=true`; `phoneNumber--extension`, name `extension`, `aria-required=false`. |
| Consent | Invisible checkboxes marked `phone-sms-opt-in` and `phone-whatsapp-opt-in`; labels SMS Opt-in and WhatsApp Opt-in. Required state unknown. |

No native `required` attribute was recorded on the above controls. Stars and
`aria-required` are separate observations; a star alone does not establish native
browser validation. Dropdown menus were not opened or their options captured.
No date or upload control was observed on these first two states. My Experience
adds separately observed date/upload markup, documented below.

## Fixture boundaries

- `application-chooser.html`: minimal chooser controls. Dialog wrapper/heading id
  are synthetic scaffolding. The external LinkedIn iframe is omitted to keep the
  fixture offline; the observed iframe remains documented above.
- `my-information.html`: minimal field and widget structures. Direct wrapper
  nesting and label associations are simplified from nearest-parent and label
  evidence, not an exact DOM reconstruction. Generated ids are omitted or replaced
  with `synthetic-*`; empty captions/options replace selected answers. The two
  unlabeled invisible helper text inputs and site header/footer chrome are omitted.
  Radio-group required decoration is omitted because its exact DOM was not captured.
- No control values, checked/selected state, candidate names, addresses, phones,
  email, filenames, account identity, credentials, cookies, scripts, remote resources,
  or working links are included. The only names are field labels/structural names.
- Fixture counts will differ from live counts. Local fixture checks establish
  structural usability only; they do not establish live interaction, upload,
  dropdown, gate, or navigation behavior.

## Remaining supervised capture

Four wizard pages now have structural evidence and blank fixtures; Review has
user-reported control labels only. The user accepted M12.2 with these evidence
gaps on 2026-11-23; the missing facts remain unverified. No generic Review snapshot was taken because its summary
can contain candidate answers. The computer-use tool located the correct window
but could not attach after refreshing window selection and retrying (reported
`window id 329180 no longer belongs to Chrome; current owner is Chrome`). No
Review DOM facts or Review fixture are invented. Workday navigation, file
attachment and submission remain manual. The browser is left open for the user.

## My Experience capture, 2026-11-23

Source: `.tmp/workday_recon/mavenir-m12-2-20261123-085753/01-my-experience.json`,
captured only after the user confirmed the page was ready. URL unchanged from
the earlier states. Scan: 203 elements, not truncated; zero forms, passwords,
iframes or open shadow roots; one file input. M5: `partial`, 10 supported,
14 ambiguous, 0 unsupported, 24 informational; `no_form_element`. M5's categories
do not establish support for custom controls or repeated sections.

| Area | Verified structure |
|---|---|
| Work experience | Text inputs with names `jobTitle`, `companyName`, `location`, all `aria-required=true`; checkbox `currentlyWorkHere`, `aria-required=false`; textarea `roleDescription`, `aria-required=true`. Live ids have prefix `workExperience-10--`; this single observation does not establish stable numbering. |
| Work dates | Wrappers `formField-startDate` / `formField-endDate`; `dateInputWrapper` role group; separate inputs role spinbutton with automation ids `dateSectionMonth-input` and `dateSectionYear-input`, aria-label Month/Year and `aria-required=true`; sibling month/year display divs and `dateIcon` role button. Associated legends From* / To*. No native date input observed; calendar popup, ranges and editing behavior unverified. |
| Education search | `education-11--school` and `education-11--fieldOfStudy` inputs with `aria-required=true`, nested in `multiSelectContainer` / `multiselectInputContainer`, with selection-label/instruction/icon markers. No search results or available choices captured. |
| Education other | Degree button `education-11--degree`, name degree, `aria-haspopup=listbox`; text gradeAverage input `aria-required=true`; firstYearAttended / lastYearAttended each use a year-only spinbutton under dateInputWrapper, `aria-required=true`. Legends From* / To (Actual or Expected)*. |
| Language | `language-12--language` button, name language, `aria-haspopup=listbox`; native checkbox with `aria-required=false` labelled I am fluent in this language. Five additional opaque-id dropdown buttons with `aria-haspopup=listbox` observed; meaning/options not recorded here. |
| Repeated sections | Four buttons marked `add-button`, all under the same nearest `applyFlowMyExpPage` marker. No Add click, section creation, deletion or numbering change observed. |
| Upload | `attachments-FileUpload` contains `file-upload-drop-zone` with a visible type=button marked `select-files`, id `resumeAttachments--attachments`; hidden type=file input marked `file-upload-input-ref`. No accept, native required or aria-required attribute recorded on the file input. No file selected/read/uploaded; attachment-chip/replacement behavior and file restrictions unverified. |
| LinkedIn | Text input `socialNetworkAccounts--linkedInAccount`, name linkedInAccount, `aria-required=false`, label Please enter your LinkedIn account URL. |
| Navigation | `pageFooterBackButton` and `pageFooterNextButton` buttons. User alone navigates. |

`my-experience.html` preserves these representative control structures with blank
controls. Live repeated indices 10/11/12 become 1; generated ids, five opaque-id
language dropdowns, invisible helper inputs and site chrome are omitted. Fieldset
and direct wrapper nesting are simplified scaffolding from the captured legend
and nearest-parent evidence, not a full DOM reconstruction. Empty upload/calendar
buttons have no behavior. Repeatable-section filling remains deferred by the plan.

## Application Questions capture, 2026-11-23

Source: `.tmp/workday_recon/mavenir-m12-2-20261123-085753/02-application-questions.json`,
captured after the user confirmed readiness. 137 structural elements, not
truncated; zero forms, passwords, file inputs, iframes or open shadow roots.
M5 `partial`: 3 supported, 11 ambiguous, 0 unsupported, 20 informational;
`no_form_element`. These classifications do not verify Workday fill support.

Unlike earlier captures, the query-stripped URL is now
`https://mavenir.wd1.myworkdayjobs.com/en-US/Mavenir_Careers/job/Bangalore%2C-India/Senior-Member-of-Technical-Staff---III--Testing---Validation_R0016290-1/apply/applyManually`.
This verifies a locale-prefixed application route with an `/apply/applyManually`
suffix for this observation only; the exact navigation/redirect that changed it
was user-driven and unobserved. Do not infer the wizard step from URL alone.

The page marker is `applyFlowPrimaryQuestionsPage`. Question wrappers use
`formField-<opaque-question-id>` and `richText`; labels were associated through
legends. Controls use `primaryQuestionnaire--<opaque-question-id>` ids.

- Nine custom buttons have type button, `aria-haspopup=listbox`, an opaque name,
  and a companion invisible text input. Questions concern work authorization,
  minimum age, relatives at the employer, essential duties, relocation, employment
  type, travel, management experience and home-office work. No native required or
  aria-required attribute was captured on these buttons. Some legends end with
  an asterisk; this alone does not establish native validation. No option lists
  were opened/captured and no answer was read or inferred.
- Availability date: `dateInputWrapper` role group with separate month, day and
  year spinbutton inputs (`dateSectionMonth-input`, `dateSectionDay-input`,
  `dateSectionYear-input`), each `aria-required=true`; matching display divs and
  `dateIcon` role button. Legend: What is your availability date?*. This adds a
  day segment to the previously observed work/education date patterns; editing,
  range validation and calendar behavior remain unverified.
- Current salary is a textarea with `aria-required=false`; salary expectations
  is type text with `aria-required=true`. Neither has a captured name or native
  required attribute. No salary answer is stored in fixtures.
- Navigation buttons retain `pageFooterBackButton` / `pageFooterNextButton`.

`application-questions.html` is a representative subset: two blank dropdown
questions with invisible blank helpers, the three-segment availability date,
and both salary controls. The other seven dropdowns and site chrome are omitted;
opaque ids/names are replaced with `synthetic-*`. Legends and direct nesting are
simplified scaffolding from label/nearest-parent evidence. No selected captions,
available choices, candidate values or working actions are included. This is
reconnaissance only; it adds no mapping, approval or fill behavior.

## Voluntary Disclosures capture, 2026-11-23

Source: `.tmp/workday_recon/mavenir-m12-2-20261123-085753/03-voluntary-disclosures.json`,
captured after user confirmed readiness. Same locale-prefixed application URL
as Application Questions, demonstrating that this URL does not distinguish these
two steps. 94 elements, not truncated; zero forms, passwords, files, iframes or
open shadow roots. M5 `partial`: 4 supported, 2 ambiguous, 0 unsupported,
13 informational; `no_form_element`. This is scanner output only, not evidence
of permission to map/fill or of Workday control support.

- Page marker `applyFlowVoluntaryDisclosuresPage`.
- Gender: `formField-gender` wrapper, button `personalInfoPerson--gender`, name
  gender, type button, `aria-haspopup=listbox`, label Please select your gender.*.
  Invisible companion text input. No native required or aria-required captured.
- Date of birth: wrapper `formField-dateOfBirth`; `dateInputWrapper` role group,
  id `personalInfoPerson--dateOfBirth`; month/day/year spinbutton inputs with
  corresponding `dateSectionMonth-input`, `dateSectionDay-input`,
  `dateSectionYear-input` markers, all `aria-required=true`, matching display
  divs, and a `dateIcon` role button. Legend Please enter your date of birth.*.
- Nationality: `formField-nationality` wrapper, button
  `personalInfoPerson--nationality`, name nationality, type button,
  `aria-haspopup=listbox`; label Please select your primary nationality.
  Invisible companion text input. No native required or aria-required captured.
- Terms: checkbox `termsAndConditions--acceptTermsAndAgreements`, name
  acceptTermsAndAgreements, `aria-required=true`, under
  `formField-acceptTermsAndAgreements`; label I agree to the Terms and Conditions*.
- Back/Next footer markers unchanged. No answers, selected/checked state, popup
  options, calendar interactions or submission were read/performed.

`voluntary-disclosures.html` reproduces blank representative structures with
simplified fieldset/label nesting. Instructional prose and site chrome are omitted.
It stores no gender, birth date, nationality or consent decision. The dormant
question-category registry (BLAST section 17) was not changed by this work.

## Verification and remaining limits

All five fixtures were checked locally in Chromium for blank controls, no saved
checked/selected attributes, no scripts/remote resources, and successful structural
scan completion without truncation. The chooser correctly yields M5 `failed`
(no form controls); the four wizard fixtures yield `partial`. Targeted checks
confirmed six date segments/one empty file input on My Experience; three date
segments/two representative dropdowns/two hidden helpers on Application Questions;
three date segments/two dropdowns/one unchecked required terms checkbox on
Voluntary Disclosures. The corrected scanner privacy check passed separately
(eight planted values absent). No application behavior changed; full regression
was not rerun. These checks are local fixture evidence only.

Still unverified: sign-in/gate/expiry behavior; opened dropdown choices and search
results; calendar interaction and validation; file upload/attachment transitions;
repeatable-section actions; Review DOM/automation ids; submission. A second
employer was not observed. No automated clicks, fills, uploads or submissions
occurred. No Workday runtime code was added to `app/`.
