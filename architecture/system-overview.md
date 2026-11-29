# System Overview

## Scope and data flow

Local Python 3.11, FastAPI, Jinja2 plain forms, Playwright/Chromium, Pydantic, SQLite and YAML; one application at a time. [BLAST](../BLAST.md) owns policy and [task plan](../task_plan.md) owns status.

```text
Job URL -> temporary reader -> deterministic extraction -> SQLite job record
Verified profile + discovered fields -> mapping proposals -> human review -> signed approval
Greenhouse approval -> controlled execution -> read-back -> explicit final confirmation -> one submit attempt
Workday temporary browser -> manual sign-in/navigation -> current-page review -> confirmed scoped fill -> read-back
Greenhouse execution/submission hooks -> runs/events + submission records -> /applications
Workday browser/review/fill hooks -> session runs/page events -> /workday-applications
User outcome reports -> separate local report fields; no inferred technical success
```

## Components and boundaries

| Component | Responsibility | Boundary |
|---|---|---|
| FastAPI/services | Typed requests, deterministic coordination and state checks | ATS selectors stay in adapters |
| Job intelligence | Extract explicit job facts and persist issues/source URL | No candidate data or retained raw HTML; source query is preserved |
| Candidate profile | Validate and atomically save explicit local facts/provenance | No invented facts, credentials or silent correction persistence |
| Discovery | Inspect supported page structure, labels, required evidence and gates | Transient reports; no candidate answer export |
| Mapping | Exact normalized aliases/verified answers and compatibility checks | No fuzzy/LLM matching or implicit approval |
| Review | Transient decisions, HMAC artifact, expiry/profile/rule checks | Workday additionally checks current page binding via browser callback |
| Greenhouse execution | Approval/page checks, confirmed fill/upload and read-back | No overwrite or submit; executor itself never clicks buttons |
| Greenhouse submission | Reinspection, atomic claim, one confirmed native click, evidence/reconciliation | No retry; uncertainty stays unknown |
| Workday adapter | Current-page scoped text/phone/date/resume actions | One attempt per review; navigation/submission and repeated sections remain manual; live evidence limits apply |
| Greenhouse tracking | Runs/events linked to separate submission records | A user report does not change technical state |
| Workday tracking | Separate session runs and fixed page events/counts | No candidate values, filenames, browser driving or technical submission claim |

See [data contracts](data-contracts.md), [lifecycle](application-lifecycle.md), [tracking](application-tracking.md), [review](review-and-approval.md) and [Workday SOP](workday.md) for exact interfaces and limits.

## Failure and privacy

Access gates block automation; unknown fields remain visible for manual handling. Browser closure, stale approval and uncertain writes stop the affected operation. An application is not complete merely because all attempted writes verified. No restart restores a browser, approval or automatic retry.

Discovery/mapping/review and field-level results remain transient; only the documented metadata is persisted. Application code does not maintain a cleanup scheduler. Development/reconnaissance evidence exists separately and is subject to the [retention policy](../BLAST.md#10-global-invariants-and-privacy); manual cleanup must be explicitly scoped. No credentials or browser sessions may be persisted.
