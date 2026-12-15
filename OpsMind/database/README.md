# OpsMind SQLite

From the project root, `python -m database.db` initializes the 11 tables. `python -m database.seed` loads the demo into an empty database. Set `DATABASE_PATH` in the environment or the root `.env` to select a different file.

- `schema.sql` defines the schema.
- `db.py` opens the shared database with foreign keys enabled.
- `connection.py` and `repositories.py` expose the Operations Agent's read-only tools.
- `queries.py` provides monitoring context and recommendation queries.
- `services/records.py` owns user-entered edits and progress updates.
- `services/approval_service.py` owns atomic approval, application, and audit logging.

For the handoff payload and action contracts, see [the integration report](../OPSMIND_INTEGRATION_REPORT_AR.md).
