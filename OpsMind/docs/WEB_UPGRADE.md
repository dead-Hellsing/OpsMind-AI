# OpsMind web workspace

Start the OpsMind workspace with `python run.py` at http://127.0.0.1:8000. FastAPI serves the frontend and uses the shared services and SQLite database.

## Included

- A responsive standalone HTML/CSS/JavaScript frontend, served by FastAPI. No Node build step, external font, or frontend CDN is required.
- Overview with live operational counts, task distribution, capacity, and recent executed decisions.
- Employee skills and capacity management; project creation and editing; task creation, editing, search and status filters.
- Task prerequisites, progress notes, and a chronological progress history.
- Assignment planning, schedule risk assessment, and optional configured model diagnosis.
- Manager approval/rejection with notes, transaction-time checks, and an execution audit trail.
- Readable proposals for assignment, reassignment, deadline extension, priority change, and task splitting. The underlying action handlers already existed and are reused.
- CSV exports with spreadsheet formula protection and downloadable agent assessments.
- Configuration status without exposing API keys; local-origin write protection and host checks.

## Corrections

- Imported demo loading now refuses to overwrite existing records unless explicitly requested with `reset=True`; the command-line reset flag remains explicit.
- Completing the last prerequisite releases an assigned dependent task from its dependency block.
- Invalid hours, progress, duplicate skill names, invalid levels, and missing edited records are rejected in the shared service layer.
- Projects with unfinished tasks cannot be completed; completed projects must be reopened before adding tasks.
- API writes use validated contracts and return clear conflict/not-found/validation responses.

## Runtime boundaries

This is a local manager workspace, bound to loopback by default. It does not implement multiple user accounts, roles, remote access, or background scheduling. A company-wide hosted deployment would need authentication, authorization, HTTPS, an operating deployment environment, and a backup policy. These are separate from the local manager workflow.

Local assignment planning and schedule monitoring do not require a paid model. LLM planning requires `requirements-ai.txt` and provider configuration in `.env`. Diagnosis requires `PROBLEM_SOLVING_MODEL` and `PROBLEM_SOLVING_API_KEY` in `.env.problem_solving`. The Settings page reports their presence; presence does not prove network/model connectivity.

The web tests use isolated temporary databases. Legacy agent unit tests use explicit mock repositories rather than the operational database. Default `pytest` runs exclude provider integration modules; opt in with `--live-model-tests` when those checks are needed. Missing optional agent/browser dependencies skip their test modules during collection.

`python verify_web_model.py --live` exercises the configured diagnosis model and, if it proposes an action, the approval path against a temporary demo database. It never applies the result to the manager's database.
