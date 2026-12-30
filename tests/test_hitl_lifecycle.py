from fastapi.testclient import TestClient

from app.main import create_app


def test_hitl_approval_reject_and_invalid_decisions():
    client = TestClient(create_app())

    # Trigger high-risk tool to create a pending approval
    run_resp = client.post(
        "/agent/run",
        json={
            "session_id": "sess-hitl-reject",
            "prompt": "Delete obsolete record",
            "planned_tool": "delete_record",
            "tool_arguments": {"record_id": "rec-99"},
        },
    )
    assert run_resp.status_code == 200
    body = run_resp.json()
    assert body["status"] in {"paused", "awaiting_approval", "pending_approval"}

    pending_resp = client.get("/approvals/pending", params={"session_id": "sess-hitl-reject"})
    assert pending_resp.status_code == 200
    pending = pending_resp.json()
    assert len(pending) >= 1
    approval_id = pending[0]["approval_id"]

    # Rejecting with 'pending' should return 400
    bad_resp = client.post(f"/approvals/{approval_id}/resolve", json={"decision": "pending"})
    assert bad_resp.status_code == 400

    # Valid rejection
    reject_resp = client.post(f"/approvals/{approval_id}/resolve", json={"decision": "rejected"})
    assert reject_resp.status_code == 200
    assert reject_resp.json() == {"approval_id": approval_id, "status": "rejected"}

    # Re-resolving an already resolved approval should return 404
    repeat_resp = client.post(f"/approvals/{approval_id}/resolve", json={"decision": "approved"})
    assert repeat_resp.status_code == 404


def test_web_search_executes_via_agent_run_and_persists_history():
    client = TestClient(create_app())

    run_resp = client.post(
        "/agent/run",
        json={
            "session_id": "sess-web-search",
            "prompt": "Search for FastAPI SQLite patterns",
            "planned_tool": "web_search",
            "tool_arguments": {"query": "FastAPI SQLite patterns", "limit": 2},
        },
    )
    assert run_resp.status_code == 200

    history_resp = client.get("/sessions/sess-web-search/history", params={"limit": 10})
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history) >= 1
