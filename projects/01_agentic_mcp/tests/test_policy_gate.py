from fastapi.testclient import TestClient

from app.main import create_app
from app.policy_gate import PolicyConfig, evaluate_tool_call
from app.schemas import ApprovalStatus


def test_allowlisted_tool_approved():
    decision = evaluate_tool_call(session_id="s1", tool_name="youtube_transcript")
    assert decision.status == ApprovalStatus.APPROVED


def test_unlisted_tool_denied():
    decision = evaluate_tool_call(session_id="s1", tool_name="shell_exec")
    assert decision.status == ApprovalStatus.DENIED
    assert decision.reason == "tool_not_allowlisted"


def test_sensitive_tool_requires_human_approval():
    policy = PolicyConfig(
        allowlist=frozenset({"publish_summary"}),
        human_approval_required=frozenset({"publish_summary"}),
    )
    pending = evaluate_tool_call(session_id="s1", tool_name="publish_summary", policy=policy)
    assert pending.status == ApprovalStatus.PENDING_HUMAN
    assert pending.approval_id == "apr_s1_publish_summary"

    approved = evaluate_tool_call(
        session_id="s1",
        tool_name="publish_summary",
        approved_tools=["publish_summary"],
        policy=policy,
    )
    assert approved.status == ApprovalStatus.APPROVED


def test_api_analyze_happy_path_and_denial():
    client = TestClient(create_app(analyzer=lambda url: f"mock:{url}"))

    ok = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-1",
            "requested_tools": ["youtube_transcript"],
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "completed"
    assert "mock:" in ok.json()["summary"]

    denied = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-1",
            "requested_tools": ["drop_database"],
        },
    )
    assert denied.status_code == 403
