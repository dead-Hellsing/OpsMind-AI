import json
from typing import Any, Optional

from database.db import get_connection


def save_diagnosis_recommendation(
    agent_name: str,
    task_id: int,
    recommendation_type: str,
    proposed_action: dict[str, Any],
    reasoning: str,
    diagnosis_summary: Optional[str] = None,
    confidence_score: Optional[float] = None,
) -> int:
    """حفظ توصية جديدة من أي Agent وإرجاع رقم التوصية (ID)."""
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        pending = conn.execute(
            """SELECT id, proposed_action_json FROM Agent_Recommendations
               WHERE agent_name=? AND task_id=? AND recommendation_type=? AND status='PENDING'""",
            (agent_name, task_id, recommendation_type),
        )
        for row in pending:
            if json.loads(row["proposed_action_json"]) == proposed_action:
                return row["id"]
        cur = conn.execute(
            """
            INSERT INTO Agent_Recommendations
            (agent_name, task_id, recommendation_type, diagnosis_summary, proposed_action_json, reasoning, confidence_score, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING')
            """,
            (
                agent_name,
                task_id,
                recommendation_type,
                diagnosis_summary,
                json.dumps(proposed_action, ensure_ascii=False),
                reasoning,
                confidence_score,
            ),
        )
        conn.commit()
        return cur.lastrowid
