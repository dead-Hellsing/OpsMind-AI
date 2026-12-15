# OpsMind AI

## Web workspace

A responsive frontend with a FastAPI backend, using the existing agents, approval services, and SQLite records.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Open http://127.0.0.1:8000. Alternatively run `powershell -ExecutionPolicy Bypass -File .\start.ps1` from this folder. The app uses the existing database; startup never seeds or resets your data.

See [web workspace changes and runtime scope](docs/WEB_UPGRADE.md) and [verification results](docs/VERIFICATION.md). Optional AI dependencies are in `requirements-ai.txt`.

The [capacity and follow-up phase](docs/CAPACITY_AND_FOLLOWUP.md) adds dated capacity previews, explicit remaining-hour updates, and a Solution follow-up page. The work calendar currently assumes Monday-Friday.

### Verify

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests/test_web_api.py tests/test_security.py tests/test_web_browser.py -q
```

The browser acceptance test uses installed Chrome or Edge on Windows. On other systems, install a Playwright Chromium browser with `python -m playwright install chromium`. All new tests use temporary databases.

## Demo data

The optional `python -m database.seed` command loads `data/dataset.csv` and refuses to overwrite a populated database unless explicitly reset. Set `DATABASE_PATH` to use a separate database for rehearsals. The default file is `database/opsmind.db`.

## Demo

1. In **AI Operations**, generate an assignment for **Build Login API**.
2. In **Approval Center**, approve the Operations recommendation. The task is assigned to Ahmed and its allocated hours are added to his workload.
3. In **Tasks**, save progress and a blocker note on an assigned task.
4. In **AI Operations**, assess **Database Migration** and download the Problem-Solving input when it is routed for review. Monitoring uses today's date, so the risk of dated demo tasks changes over time.
5. The demo contains one prewritten Problem-Solving recommendation for approval testing. Its suggested assignee must still have enough capacity when the manager approves it. To generate a new diagnosis, configure the model and select Analyze delay.

## Optional model planning and LangGraph

Install `requirements-ai.txt`, copy `.env.example` to `.env`, and configure your own provider, model, and API key. Select **Use configured LLM for planning** in AI Operations. If LangGraph is installed, the Operations workflow uses its conditional route. The app also runs with the base dependencies and local Python routing. Monitoring and approval revalidation use deterministic Python and SQLite.

See [the current Problem-Solving implementation report](PROBLEM_SOLVING_REPORT_AR.md). Historical integration notes are in [Problem-Solving handoff and remaining work](OPSMIND_INTEGRATION_REPORT_AR.md). The design documents in `docs/` describe the intended system.
