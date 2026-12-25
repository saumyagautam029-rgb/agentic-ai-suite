def test_api_pending_human_then_approved_retry():
    client = TestClient(create_app(runner=_FakeRunner()))

    pending = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-hitl",
            "requested_tools": ["publish_summary"],
            "approved_tool_calls": [],
        },
    )
    assert pending.status_code == 200
    pending_body = pending.json()
    assert pending_body["status"] == ApprovalStatus.PENDING_HUMAN.value
    assert pending_body["summary"] is None
    assert pending_body["decisions"][0]["approval_id"] == "apr_sess-hitl_publish_summary"

    pending_trace = client.get(f"/traces/{pending_body['trace_id']}")
    assert pending_trace.status_code == 200
    assert pending_trace.json()["status"] == ApprovalStatus.PENDING_HUMAN.value

    approved = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-hitl",
            "requested_tools": ["publish_summary"],
            "approved_tool_calls": ["publish_summary"],
        },
    )
    assert approved.status_code == 200
    approved_body = approved.json()
    assert approved_body["status"] == "completed"
    assert "mock:" in approved_body["summary"]
    assert approved_body["decisions"][0]["status"] == ApprovalStatus.APPROVED.value

    approved_trace = client.get(f"/traces/{approved_body['trace_id']}")
    assert approved_trace.status_code == 200
    assert approved_trace.json()["status"] == "completed"
