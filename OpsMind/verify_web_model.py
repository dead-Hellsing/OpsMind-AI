"""Opt-in live diagnosis acceptance check against a disposable demo database."""
import argparse
import json
import os
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory


def safe_error(exc):
    import re
    from dotenv import dotenv_values
    values = {**dotenv_values(Path(__file__).with_name(".env")),
              **dotenv_values(Path(__file__).with_name(".env.problem_solving")), **os.environ}
    text = str(exc)
    for name, value in values.items():
        if value and any(word in name.upper() for word in ("API_KEY", "TOKEN", "SECRET", "PASSWORD")):
            text = text.replace(value, "[redacted]")
    return re.sub(r"(?i)(bearer\s+|sk-|AQ\.|AIza)[\w.\-]+", "[redacted]", text)[:900]


def run():
    from fastapi.testclient import TestClient
    from database.db import get_connection
    from database.seed import seed_from_csv
    from web_api import app

    original = os.environ.get("DATABASE_PATH")
    try:
        with TemporaryDirectory() as directory:
            os.environ["DATABASE_PATH"] = str(Path(directory) / "live-check.db")
            seed_from_csv()
            with get_connection() as conn:
                conn.execute("DELETE FROM Agent_Recommendations")
                conn.execute("UPDATE Tasks SET start_date=?,deadline=? WHERE id=1",
                             ((date.today()-timedelta(days=16)).isoformat(), (date.today()-timedelta(days=4)).isoformat()))
            with TestClient(app, headers={"X-OpsMind-Client": "workspace"}) as client:
                before = client.get("/api/tasks/1").json()["task"]
                try:
                    response = client.post("/api/tasks/1/diagnose")
                except Exception as exc:
                    return {"status": "FAILED", "error_type": type(exc).__name__,
                            "detail": safe_error(exc), "production_data_changed": False}
                if response.status_code != 200:
                    return {"status": "FAILED", "http_status": response.status_code,
                            "detail": response.json().get("detail"), "production_data_changed": False}
                result = response.json()
                diagnosis = result.get("problem_solving_output")
                assert diagnosis and diagnosis["diagnosis_summary"]
                assert client.get("/api/tasks/1").json()["task"] == before
                recommendation_id = result.get("recommendation_id")
                if recommendation_id:
                    decision = client.post(f"/api/recommendations/{recommendation_id}/decision",
                                           json={"decision": "APPROVED", "note": "Isolated live acceptance check"})
                    assert decision.status_code == 200, decision.text
                    data = client.get("/api/workspace").json()
                    assert len(data["activity"]) == 1
                return {"status": "PASS", "diagnosis": diagnosis["diagnosis_summary"],
                        "action": (diagnosis.get("proposed_action") or {}).get("action"),
                        "approval_path_exercised": bool(recommendation_id), "production_data_changed": False}
    finally:
        if original is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Allow actual model calls, which may incur provider usage.")
    args = parser.parse_args()
    if not args.live:
        parser.error("Pass --live to explicitly enable the model acceptance check.")
    print(json.dumps(run(), ensure_ascii=False, indent=2))
