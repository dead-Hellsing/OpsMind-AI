# OpsMind documentation

Start with [the web workspace overview](WEB_UPGRADE.md) and the root [README](../README.md) for current setup and commands.

The implementation uses SQLite tables for employees, skills, projects, tasks, dependencies, progress, recommendations, approval decisions, execution logs, and split-task relationships. `database/schema.sql` is the current database definition.

The services in `services/records.py`, `services/ai_service.py`, and `services/approval_service.py` support the FastAPI web workspace. Approved actions are checked and executed transactionally and recorded in `Action_Logs`.

The root Arabic integration and agent reports describe earlier milestones and may refer to older behavior. Use the current source, web upgrade document, and test results for the latest behavior.

Offline regression tests for the web workspace are in `tests/test_web_api.py`, `tests/test_security.py`, and `tests/test_web_browser.py`. Provider integration tests require separate model credentials and optional dependencies.
