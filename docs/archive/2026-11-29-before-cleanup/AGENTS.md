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

Current process (2026-11-26): run the regression suite and update status/handoff
documents only after the user confirms milestone completion, unless they separately
request a document update. Focused checks may run during implementation. A request
to update documents does not itself confirm completion or authorize regression.
M15 is authorized and in progress: approved Workday text filling and M15.2 static
checks are implemented; dropdown/date/upload work remains pending. The older
reconnaissance-only wording below is historical; current amendments and handoff
take precedence. M16/M17 remain unstarted and unauthorized.

Read `BLAST.md`, `task_plan.md`, `findings.md`, `progress.md`, `CHATGPT_HANDOFF.md`, and relevant SOPs. Follow current amendments over historical status text. Complete only authorized work; update handoff records and report using BLAST section 11. Workday currently has reconnaissance/documentation only; later milestones require authorization. Never invent candidate facts, persist credentials, or bypass access controls. Filling requires approval; submission requires explicit per-application confirmation and permits one native click without retry. Keep personal data out of commits, fixtures, logs, and screenshots.
