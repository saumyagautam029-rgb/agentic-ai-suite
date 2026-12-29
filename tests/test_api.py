from fastapi.testclient import TestClient


def test_health_and_tools(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    tools = client.get("/api/v1/tools")
    assert tools.status_code == 200
    names = {item["name"] for item in tools.json()}
    assert {"web_search", "delete_record"}.issubset(names)


def test_low_risk_tool_executes_and_persists(client: TestClient) -> None:
    payload = {
        "session_id": "test-session-1",
        "agent_name": "research-agent",
        "prompt": "Find MCP notes",
        "planned_tool": "web_search",
        "tool_arguments": {"query": "MCP"},
    }
    res = client.post("/api/v1/agent/run", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "completed"
    assert len(data["tool_calls"]) == 1
    assert data["pending_approvals"] == []

    history = client.get("/api/v1/sessions/test-session-1/history")
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["status"] == "completed"


def test_high_risk_tool_gates_and_resolves_approval(client: TestClient) -> None:
    payload = {
        "session_id": "test-session-2",
        "agent_name": "ops-agent",
        "prompt": "Delete stale record",
        "planned_tool": "delete_record",
        "tool_arguments": {"record_id": "rec-99"},
    }
    run_res = client.post("/api/v1/agent/run", json=payload)
    assert run_res.status_code == 200
    run_data = run_res.json()
    assert run_data["status"] == "awaiting_approval"
    assert len(run_data["pending_approvals"]) == 1

    approval_id = run_data["pending_approvals"][0]["approval_id"]

    pending = client.get("/api/v1/approvals/pending", params={"session_id": "test-session-2"})
    assert pending.status_code == 200
    assert [a["approval_id"] for a in pending.json()] == [approval_id]

    resolve_res = client.post(
        f"/api/v1/approvals/{approval_id}/resolve",
        json={"decision": "approved"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json() == {"approval_id": approval_id, "status": "approved"}

    # Invalid decision should be rejected with 400
    bad_res = client.post(
        f"/api/v1/approvals/{approval_id}/resolve",
        json={"decision": "pending"},
    )
    assert bad_res.status_code == 400