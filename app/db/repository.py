import json
from datetime import datetime, timezone
from typing import Any

from app.db.database import get_db_connection
from app.schemas.agent import ApprovalRequest, ApprovalStatus, RiskLevel, ToolCallRecord


def save_agent_run(
    *,
    session_id: str,
    agent_name: str,
    prompt: str,
    output: str,
    status: str,
    tool_calls: list[ToolCallRecord] | None = None,
) -> int:
    """Persist an agent execution record and return its row ID."""
    serialized_tools = json.dumps(
        [call.model_dump(mode="json") for call in (tool_calls or [])]
    )

    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO agent_runs (session_id, agent_name, prompt, output, status, tool_calls_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, agent_name, prompt, output, status, serialized_tools),
        )
        return int(cursor.lastrowid)


def get_session_history(session_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """Fetch recent agent runs for a given session."""
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, agent_name, prompt, output, status, tool_calls_json, created_at
            FROM agent_runs
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "session_id": row["session_id"],
            "agent_name": row["agent_name"],
            "prompt": row["prompt"],
            "output": row["output"],
            "status": row["status"],
            "tool_calls": json.loads(row["tool_calls_json"]),
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def create_approval_request(
    request: ApprovalRequest,
    payload: dict[str, Any] | None = None,
) -> ApprovalRequest:
    """Insert a pending human-in-the-loop approval request."""
    serialized_payload = json.dumps(payload or {})

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO approval_requests (
                approval_id, session_id, tool_name, risk_level, status, reason, payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request.approval_id,
                request.session_id,
                request.tool_name,
                request.risk_level.value,
                request.status.value,
                request.reason,
                serialized_payload,
            ),
        )

    return request


def list_pending_approvals(session_id: str | None = None) -> list[ApprovalRequest]:
    """Return pending approval requests, optionally filtered by session."""
    with get_db_connection() as conn:
        if session_id:
            rows = conn.execute(
                """
                SELECT approval_id, session_id, tool_name, risk_level, status, reason, created_at
                FROM approval_requests
                WHERE status = 'pending' AND session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT approval_id, session_id, tool_name, risk_level, status, reason, created_at
                FROM approval_requests
                WHERE status = 'pending'
                ORDER BY created_at ASC
                """
            ).fetchall()

    return [
        ApprovalRequest(
            approval_id=row["approval_id"],
            session_id=row["session_id"],
            tool_name=row["tool_name"],
            risk_level=RiskLevel(row["risk_level"]),
            status=ApprovalStatus(row["status"]),
            reason=row["reason"],
            created_at=datetime.fromisoformat(row["created_at"].replace("Z", "+00:00")),
        )
        for row in rows
    ]


def resolve_approval(approval_id: str, new_status: ApprovalStatus) -> bool:
    """Approve or reject a pending request. Returns True if a row was updated."""
    if new_status == ApprovalStatus.PENDING:
        raise ValueError("new_status must be APPROVED or REJECTED.")

    resolved_at = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE approval_requests
            SET status = ?, resolved_at = ?
            WHERE approval_id = ? AND status = 'pending'
            """,
            (new_status.value, resolved_at, approval_id),
        )
        return cursor.rowcount > 0