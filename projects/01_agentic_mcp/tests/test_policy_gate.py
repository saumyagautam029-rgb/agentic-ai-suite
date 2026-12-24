def test_api_pending_human_approval_and_trace():
    client = TestClient(create_app(runner=_FakeRunner()))

    pending = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-approval",
            "requested_tools": ["publish_summary"],
            "approved_tool_calls": [],
        },
    )
    assert pending.status_code == 200
    body = pending.json()
    assert body["status"] == "pending_human"
    assert body["summary"] is None
    assert body["decisions"][0]["approval_id"] == "apr_sess-approval_publish_summary"

    trace = client.get(f"/traces/{body['trace_id']}")
    assert trace.status_code == 200
    assert trace.json()["status"] == "pending_human"
