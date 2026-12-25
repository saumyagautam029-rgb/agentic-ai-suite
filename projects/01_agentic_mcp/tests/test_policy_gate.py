from fastapi.testclient import TestClient

from app.agent_service import MockSuiteRunner
from app.main import create_app
from app.policy_gate import PolicyConfig, evaluate_tool_call
from app.schemas import ApprovalStatus


class _FakeRunner(MockSuiteRunner):
    def run_youtube(self, youtube_url: str) -> str:
        return f"mock:{youtube_url}"

    def run_finance(self, symbol: str) -> str:
        return f"mock_finance:{symbol}"


def _status_val(status: ApprovalStatus | str) -> str:
    return status.value if hasattr(status, "value") else str(status)


def test_allowlisted_tool_approved():
    decision = evaluate_tool_call(session_id="s1", tool_name="youtube_transcript")
    assert _status_val(decision.status) == _status_val(ApprovalStatus.APPROVED)


def test_unlisted_tool_denied():
    decision = evaluate_tool_call(session_id="s1", tool_name="shell_exec")
    assert _status_val(decision.status) == _status_val(ApprovalStatus.DENIED)
    assert decision.reason == "tool_not_allowlisted"


def test_sensitive_tool_requires_human_approval():
    policy = PolicyConfig(
        allowlist=frozenset({"publish_summary"}),
        human_approval_required=frozenset({"publish_summary"}),
    )
    pending = evaluate_tool_call(session_id="s1", tool_name="publish_summary", policy=policy)
    assert _status_val(pending.status) == _status_val(ApprovalStatus.PENDING_HUMAN)
    assert pending.approval_id == "apr_s1_publish_summary"

    approved = evaluate_tool_call(
        session_id="s1",
        tool_name="publish_summary",
        approved_tools=["publish_summary"],
        policy=policy,
    )
    assert _status_val(approved.status) == _status_val(ApprovalStatus.APPROVED)


def test_api_analyze_and_finance_with_traces_and_denial():
    client = TestClient(create_app(runner=_FakeRunner()))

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

    trace = client.get(f"/traces/{ok.json()['trace_id']}")
    assert trace.status_code == 200

    fin = client.post(
        "/finance",
        json={
            "symbol": "aapl",
            "session_id": "sess-1",
            "requested_tools": ["finance_quote"],
        },
    )
    assert fin.status_code == 200
    assert fin.json()["summary"] == "mock_finance:AAPL"

    denied = client.post(
        "/analyze",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=zjkBMFhNj_g",
            "session_id": "sess-1",
            "requested_tools": ["drop_database"],
        },
    )
    assert denied.status_code == 403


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
    assert pending_body["status"] == _status_val(ApprovalStatus.PENDING_HUMAN)
    assert pending_body["summary"] is None
    assert pending_body["decisions"][0]["approval_id"] == "apr_sess-hitl_publish_summary"

    pending_trace = client.get(f"/traces/{pending_body['trace_id']}")
    assert pending_trace.status_code == 200
    assert pending_trace.json()["status"] == _status_val(ApprovalStatus.PENDING_HUMAN)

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
    assert approved_body["decisions"][0]["status"] == _status_val(ApprovalStatus.APPROVED)

    approved_trace = client.get(f"/traces/{approved_body['trace_id']}")
    assert approved_trace.status_code == 200
    assert approved_trace.json()["status"] == "completed"
