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
    assert body["status"] == ApprovalStatus.PENDING_HUMAN.value
    assert body["summary"] is None
    assert body["decisions"][0]["approval_id"] == "apr_sess-approval_publish_summary"

    trace = client.get(f"/traces/{body['trace_id']}")
    assert trace.status_code == 200
    assert trace.json()["status"] == ApprovalStatus.PENDING_HUMAN.value
