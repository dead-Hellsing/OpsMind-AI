# Verification — 4 December 2026

## Current runtime

- Web workspace: `http://127.0.0.1:8000`.
- FastAPI serves the frontend and the shared SQLite-backed services.
- Optional agent dependencies are installed; LangGraph routing is enabled.
- Gemini diagnosis uses the existing isolated Problem-Solving configuration.

## Results

| Check | Result |
| --- | --- |
| Offline API, transaction, security, and agent regression suite | 59 passed |
| Installed dependency consistency (`pip check`) | No broken requirements |
| Live Gemini diagnosis on an isolated overdue demo task | Passed |
| Live actionable recommendation | REASSIGN |
| Approval and execution of the live recommendation | Passed; one action audit record |
| Operational database changed by the live check | No |
| Desktop/mobile browser acceptance journey from the earlier frontend verification | Passed |
| Manual monitoring after enabling the agent runtime | Passed |

The live check first confirmed that a diagnosis could be returned without an action. Its capacity rationale incorrectly ruled out a qualified candidate. The prompt now explicitly distinguishes the capacity requirements for whole-task reassignment from the documented date required for deadline extensions. A fresh live check then returned a validated reassignment, which was approved and applied in the disposable database.

Monitoring reports now retain the observed deadline and overdue flag, so the frontend can display the task's deadline directly rather than relying only on narrative evidence.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q
.\.venv\Scripts\python.exe -B verify_web_model.py --live
```

Live verification uses provider credits and is explicitly opt-in. Automated browser tests require the optional packages in `requirements-dev.txt`; their temporary Playwright installation was removed after the browser journey passed to recover disk space. Default test collection skips the browser module when Playwright is absent, and excludes live provider integration modules.

## Disk recovery

Only generated installation/test files were removed: abandoned pip temporary directories, the optional browser test runtime, Python bytecode caches, and the obsolete Pydantic installation backup. The virtual environment was compressed using Windows filesystem compression. Personal files, API keys, and operational records were preserved. Installation caching and bytecode generation are disabled in `start.ps1` to reduce future transient disk use.

This verifies the local manager workflow. Company-wide hosting, multiple user accounts and role-based access remain outside this local runtime's scope.

The subsequent [capacity and follow-up phase](CAPACITY_AND_FOLLOWUP.md) adds calendar reservations, reported remaining effort, and post-approval observations. Its live Gemini check returned a REASSIGN recommendation and passed approval/execution in the disposable database. Operational record counts were unchanged by the additive schema initialization.

Manual browser checks on a separate temporary database verified the refreshed colors, dated capacity preview, reported remaining-hours form, and transition from Needs review to Completed after delivery. The browser reported no console errors during that journey.

## Manager workflow simplification — 6 December 2026

- Overview now explains the next action from current records: add an employee/project/task, add task skills, request an employee recommendation, or review pending suggestions.
- The task form starts with title, project, deadline, and estimated work hours with plain explanations. Description, priority, start date, skills, and prerequisites are grouped under collapsed Additional details.
- Tasks can be saved before skills are entered. Because the existing planner requires skills, the next step opens those fields directly before requesting a recommendation.
- A recommendation links directly to review, labels its reasoning, and leaves the task unassigned until approval. Successful assignment displays the employee and a link to the task.
- An unreadable `.env` now logs a warning and allows local task management using available environment variables. The file and its credentials were not changed. Model configuration sourced only from that unreadable file remains unavailable until its file access is restored.

Validation: 36 focused tests passed (API, security, capacity/follow-up, configuration resilience, manager guidance, existing manager journey, and appearance). Browser checks covered basic task creation, adding skills, reading a recommendation, approval, assignment persistence after refresh, unavailable candidates, guide preferences, desktop, and mobile. Tests used disposable databases and no paid model calls.

The real workspace was started at `http://127.0.0.1:8000`. Read-only checks confirmed the updated assets, workspace/settings endpoints, and error-free page rendering. Record counts in all 14 existing operational tables were unchanged.

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_web_api.py tests/test_security.py tests/test_capacity_followups.py tests/test_config_resilience.py tests/test_manager_guidance_browser.py tests/test_web_browser.py tests/test_appearance_browser.py --basetemp=.test-runs/manager-verification -q
```

### Skill and prerequisite controls — 6 December 2026

The task form now uses separate skill and minimum-level dropdowns, Add/Remove controls, and a plain name field for skills not yet in the catalog. Existing skill names and levels are restored when editing; duplicates produce a readable message without requiring typed `skill:level` syntax.

Prerequisites now ask whether the task needs to wait for other work. An optional switch reveals checkboxes for unfinished tasks in the selected project. Changing projects clears previous choices; switching the prerequisite option off saves no dependencies. Existing dependencies remain visible and unchanged when editing, including legacy dependencies from another project.

Validation: 36 focused API/security/capacity/browser tests passed, covering the assignment journey, skill selection, adding a new skill, duplicate skills, project filtering, clearing selections, edit preservation, desktop/mobile, and appearance. Updated assets were also confirmed on the running local server. Browser writes used disposable databases.
