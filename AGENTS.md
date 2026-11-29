# Repository Guidelines

## Project Structure & Module Organization

JobCopilot is a local Python 3.11 application using FastAPI, Jinja2 plain HTML forms, Playwright/Chromium, Pydantic v2, SQLite, and YAML.

- `app/main.py`: application entry point and orchestration.
- `app/`: feature packages including `candidate_profile` and `form_discovery`; keep models, services, routes, and repositories within their feature.
- `app/templates/` and `app/static/`: Jinja2 templates and CSS.
- `tests/test_*.py` and `tests/fixtures/`: automated tests and synthetic HTML fixtures.
- `architecture/`: workflow SOPs and data contracts.
- `candidate_data/profile.example.yaml`: public profile example; actual profiles, resumes, `data/`, and `.tmp/` are private local artifacts.

## Build, Test, and Development Commands

Run from the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_candidate_profile.py -q
.\.venv\Scripts\python.exe -m compileall -q app
```

These create the environment, install dependencies/browser, serve locally, run tests, and check compilation. Verify `/health` at `http://127.0.0.1:8000`. No separate build step exists.

## Coding Style & Naming Conventions

Use four-space indentation, type hints, concise docstrings, `snake_case` functions/modules, `PascalCase` classes, and `UPPER_SNAKE_CASE` constants. Validate boundaries with Pydantic. Keep ATS selectors and browser interactions outside HTTP orchestration. Follow existing feature patterns; no formatter or linter is configured. Retain plain HTML forms; dependencies and frameworks require approval.

## Testing Guidelines

Use pytest with `test_*.py` files and `test_*` functions. Cover changed behavior, failure paths, and approval boundaries. Tests use synthetic local pages and fixtures without network dependencies. No numeric coverage threshold is configured. Report exact commands/results; distinguish fixture checks from supervised live verification. Playwright permits one sync instance per thread; isolate tests that launch independent sessions.

## Commit & Pull Request Guidelines

This checkout has no Git metadata, so historical commit conventions cannot be verified. If contributing through Git, use concise imperative subjects and focused commits. Describe behavior changes, verification, limitations, and related tasks/issues; include screenshots for UI changes using synthetic data.

## Safety & Agent Workflow

Read [BLAST.md](BLAST.md), [task_plan.md](task_plan.md), [findings.md](findings.md), [progress.md](progress.md), [CHATGPT_HANDOFF.md](CHATGPT_HANDOFF.md), and applicable architecture SOPs. BLAST owns policy and the task plan owns current milestone status; archived instructions are historical only.

Complete only authorized work. Update technical SOPs/contracts before or alongside behavior changes. Run focused checks during implementation. Full regression and routine status/handoff updates wait for user-confirmed milestone completion, unless the user separately requests a document update. That request does not itself confirm completion or authorize regression. Report using BLAST section 11.

Never invent candidate facts, persist credentials, or bypass access controls. Signed review and explicit confirmation precede filling; uploads require separate confirmation. Preserve existing values. Production Workday navigation and submission stay manual. Only Greenhouse permits one native submit click after explicit per-application confirmation, without retry. Keep personal data out of public docs, fixtures, logs and screenshots.
