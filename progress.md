# Progress and Verification Records

Historical results below were not rerun during the documentation cleanup. The full pre-cleanup [progress log](docs/archive/2026-11-29-before-cleanup/progress.md) and [handoff](docs/archive/2026-11-29-before-cleanup/CHATGPT_HANDOFF.md) preserve exact commands, failed attempts, corrections and acceptance records. Original temporal "next" instructions are historical only.

## Recorded M16 evidence (2026-11-29)

The user confirmed M16 completion with limits retained. The later closure entry supplies the full-run result that was missing from the initial audit's evidence. The result below is historical, not rerun for cleanup.

Closure verification (2026-11-29): full command
`.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` returned
651 passed, 1 failed, 1 known warning in 1027.45s. The failure was the existing
guard requiring SQLite imports only in `repository.py`. Corrected by moving
`WorkdayTracking` persistence into that module, keeping Workday event contracts
in `workday.py`, and updating imports; the guard was not weakened.
Post-fix commands (same venv):

- `python -m pytest tests/test_application_tracking.py::test_package_has_no_browser_network_or_background_code_and_sqlite_only_in_repository tests/test_workday_tracking.py -q -x -p no:cacheprovider`: 12 passed, 1 warning in 86.24s.
- `python -m pytest tests/test_application_tracking.py tests/test_workday_static_safety.py -q -x -p no:cacheprovider`: 51 passed, 1 warning in 38.25s.
- `python -m compileall -q app`: exit 0.

No second full-suite run was performed after this persistence-module relocation;
all affected tracking tests and the unchanged architecture guard passed. Do not
describe the original full run as entirely green. The closure record reported that the server predated the module relocation. Check current server/session state before coordinating a restart; do not close a user-controlled browser merely for documentation.

Earlier focused verification (before the persistence relocation): `pytest tests/test_workday_tracking.py tests/test_workday_static_safety.py tests/test_workday_fill.py tests/test_workday_review.py tests/test_workday_discovery.py -q -x -p no:cacheprovider`
reported 96 passed, 1 known warning in 430.52s before the final timeout correction.
`pytest tests/test_workday_tracking.py -q -x -p no:cacheprovider` reported 11
passed, 1 warning in 95.01s; after the correction, the uncertain-fill test plus
static safety suite reported 23 passed, 1 warning in 8.09s. `compileall -q app`
passed. Four synthetic desktop/mobile history checks passed with screenshots
inspected. These are focused checks, not a full regression.

Live supervised Mavenir check: user signed in and navigated between My
Information, My Experience, Application Questions and Voluntary Disclosures;
all four reviews appeared in one run. On My Information one explicitly approved
fill attempt preserved seven pre-existing values, resulting in partial status and
zero verified writes. The two salary proposals were not approved by the agent;
no live upload or submission occurred. Nine guard checks passed in the earlier
live session. Restart marked its active run interrupted. A fresh session used
the latest timeout correction, but did not exercise a live timeout. The native
window helper failed with an owner mismatch; the user navigated manually.


Limits: no live successful new writes in that session, upload, timeout, Review journey or manual submission report verified. A restart interruption was observed; broader failure cases are synthetic. These records establish no current open browser or readiness signal.

## Earlier evidence references

| Baseline | Recorded outcome | Scope/reference |
|---|---|---|
| V1 M11 | 478 passed, 1 warning; compileall passed; 18/18 supervised synthetic-data steps | [Historical progress](docs/archive/2026-11-29-before-cleanup/progress.md); no actual Submit click |
| M13 | 531 passed baseline; later 93 focused checks, 1 warning | [Historical handoff](docs/archive/2026-11-29-before-cleanup/CHATGPT_HANDOFF.md); baseline predates follow-up corrections |
| M14 | 556 passed, 1 warning in 563.52s | [Historical progress](docs/archive/2026-11-29-before-cleanup/progress.md); synthetic verification |
| Profile enrichment | `python -m pytest -q -p no:cacheprovider` in venv: 572 passed, 1 warning in 866.12s | `.tmp/profile-enrichment-regression.txt`; predates M15/M16 |
| M15 initial text/static | `python -m pytest tests/test_workday_fill.py tests/test_workday_static_safety.py -q -x -p no:cacheprovider`: 32 passed, 1 warning in 51.20s | Historical initial implementation only, not the later widget baseline |
| M15 later widgets | Fixture write coverage plus live phone selection and existing date/attachment read-back | [Archived Workday SOP](docs/archive/2026-11-29-before-cleanup/architecture/workday.md#m15-control-implementation-amendment-2026-11-28); no live date write/upload |

## 2026-11-29 documentation cleanup

Authorized by "Implement the suggested plan" after the document audit. Archived 20 original Markdown documents with a hash manifest; consolidated controls/status/decisions/handoff; updated README, Workday capabilities, M16 contracts/lifecycle/routes, privacy and retention. Original evidence and acceptance records preserved. No acceptance, live action, test result or scope extension inferred. [Disposition](docs/documentation-audit.md) tracks resolved findings and remaining decisions.

Application code, tests, dependencies, candidate data and runtime sessions were not changed by the cleanup. No application regression or live verification was run. Documentation validation command: `.\.venv\Scripts\python.exe .tmp\check_docs_cleanup.py` (read-only; no application imports). Final checks passed: 22 active/index Markdown files and 20 archived files; 121 relative links/anchors; balanced fences; all 20 archived originals byte-identical; inventory and hashes of 111 application/test/dependency files unchanged; 17 Workday model literals and 3 route paths documented; targeted stale-rule checks clear. No application regression was run.

Reviewed the documentation changes against the archived originals, including approval/credential/privacy rules, acceptance history, evidence limits, current source locations and M16 contracts. Nineteen of the original 20 active files were updated; the job-intelligence SOP already described URL preservation correctly and was retained. Two documentation indexes were added. Active content in the original set was reduced by approximately 60%, with original detail retained in the archive.

The cleanup corrected the initial audit's missing-regression finding after finding the later M16 closure entry: 651 passed and 1 failed before the persistence relocation, then passing focused checks. Remaining E1 is the absence of a post-fix full-suite run, not absence of any regression. D1 (live-write evidence threshold) and E2 (M14/M15 acceptance) remain explicit. No new policy was adopted or subsequent milestone started.
