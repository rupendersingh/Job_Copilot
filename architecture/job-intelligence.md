# Job intelligence SOP

## Goal and scope

This Milestone 3 workflow accepts one user-supplied HTTP(S) job URL, reads
accessible page content when a browser session can reach it, deterministically
extracts the approved job facts, and persists the normalized result locally.
It covers company name, job title, location, experience requirements, required
skills, responsibilities, and employment type. It does not inspect application
forms, match candidate data, fill fields, use an LLM, or submit an application.

## Preconditions

- The caller supplies a non-empty HTTP(S) URL.
- The local SQLite data directory is writable.
- Browser extraction is attempted only through the temporary, non-persistent
  `BrowserSession`; an inaccessible page is a failed extraction, not a success.

## Contracts

- Input: `JobLoadRequest(source_url)` at the API boundary, or an explicit URL
  and already-read HTML at the deterministic parser boundary.
- Output: `JobRecord` with source URL, extracted fields, extraction status,
  timestamp, and per-field `ExtractionIssue` records.
- Statuses: `complete` has no issues; `partial` has usable content but one or
  more unavailable or ambiguous fields; `failed` has no usable page content.
- Unknown scalar values are `null`; unknown list values are empty lists. An
  unavailable or ambiguous field always has an issue explaining why.

## Processing and validation

1. Validate the URL is HTTP(S); preserve it unchanged in the record.
2. Read rendered accessible HTML through the page reader. The reader does not
   retain cookies, credentials, page content, or browser state.
3. Parse semantic headings, labelled elements, and lists with deterministic
   rules. Extract only explicit page content; never infer a company, skill,
   employment type, or experience value.
4. Detect conflicting distinct values for a scalar field as ambiguous and leave
   that field unknown.
5. Normalize whitespace, deduplicate list entries while retaining order, and
   validate the typed record.
6. Persist the normalized record and its extraction issues in local SQLite;
   retrieve it by ID for the response. No candidate data is read or stored.

## Failure, retry, and handoff

- A browser navigation/read failure produces a clear failed job-load response;
  it is not retried automatically.
- Missing or ambiguous facts produce a `partial` record and remain visible to
  the user. They are not guessed.
- Empty or malformed/unusable page content produces `failed` and is not
  persisted as a complete extraction.
- *History:* the isolated Codex Playwright environment denied external network
  access until 2026-11-08, so public URL extraction stayed unverified for a
  while. **Verified live on 2026-11-12** (Milestone 11 end-to-end validation,
  secondary Greenhouse test page, temporary database): `POST /jobs` returned
  201 with `extraction_status: partial`; only the title was extracted; company,
  location, employment type, experience, skills and responsibilities were
  reported as `not_found` issues because the Greenhouse page does not use the
  semantic markup this deterministic parser looks for. That is the documented
  best-effort behaviour, not a failure: nothing was inferred.

## Logging, retention, and evidence

- Persist only the structured job facts, URL, timestamps, status, and concise
  issue reasons needed for the local record.
- Do not persist raw page HTML, cookies, credentials, screenshots, or form
  content in this milestone.
- SQLite records are application history and remain until manually deleted.

## Tests and acceptance criteria

- Unit tests cover valid, missing, ambiguous, and malformed markup.
- Repository tests cover save and retrieval without raw HTML storage.
- An API test covers a validated URL, normalized extraction result, and local
  retrieval using a deterministic fake page reader.
- A local `data:` browser test may verify rendered-content reading. A public
  URL result must be separately verified before it is claimed.
