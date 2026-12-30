from fastapi.testclient import TestClient

from app.llm.groq_client import GroqClient, LLMResponse
from app.llm.planner import build_task_plan
from app.main import app


def test_planner_defaults_to_deterministic_offline_mode():
    result = build_task_plan("Draft release notes", use_llm=False)
    assert result.provider == "local-planner"
    assert result.used_fallback is False
    assert "Draft release notes" in result.summary


def test_planner_uses_injected_groq_client_when_enabled(monkeypatch):
    def fake_generate(self, prompt: str, system_prompt: str = ""):
        return LLMResponse(
            content="1. Inspect diff\n2. Run pytest",
            model="llama-3.3-70b-versatile",
            provider="groq",
            used_fallback=False,
        )

    monkeypatch.setattr(GroqClient, "generate", fake_generate)
    result = build_task_plan("Review PR", use_llm=True)
    assert result.provider == "groq"
    assert result.used_fallback is False
    assert "Run pytest" in result.summary


def test_agent_run_endpoint_supports_use_llm_flag(monkeypatch):
    def fake_generate(self, prompt: str, system_prompt: str = ""):
        return LLMResponse(
            content="1. Check health\n2. Persist run",
            model="llama-3.3-70b-versatile",
            provider="groq",
            used_fallback=False,
        )

    monkeypatch.setattr(GroqClient, "generate", fake_generate)
    client = TestClient(app)
    res = client.post(
        "/api/v1/agent/run",
        json={
            "session_id": "sess-llm-1",
            "prompt": "Plan deployment",
            "planned_tool": "web_search",
            "tool_arguments": {"query": "release checklist"},
            "use_llm": True,
        },
    )
    assert res.status_code in (200, 202)
