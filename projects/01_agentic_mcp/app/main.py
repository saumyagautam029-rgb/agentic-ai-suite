# projects/01_agentic_mcp/app/main.py
from __future__ import annotations

from dataclasses import asdict
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from app.agent_service import MockSuiteRunner, SuiteRunner
from app.policy_gate import DEFAULT_POLICY, evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus, FinanceRequest
from app.trace_store import TraceStore


def _status_value(status: ApprovalStatus | str) -> str:
    return status.value if isinstance(status, ApprovalStatus) else str(status)


def _persist_trace(store: TraceStore, trace_id: str, payload: dict[str, Any]) -> None:
    if hasattr(store, "save_trace"):
        store.save_trace(trace_id=trace_id, payload=payload)
    elif hasattr(store, "upsert_trace"):
        store.upsert_trace(trace_id=trace_id, payload=payload)
    elif hasattr(store, "save"):
        store.save(trace_id, payload)
    else:
        raise AttributeError("TraceStore must implement save_trace, upsert_trace, or save")


def _load_trace(store: TraceStore, trace_id: str) -> dict[str, Any] | None:
    if hasattr(store, "get_trace"):
        return store.get_trace(trace_id)
    if hasattr(store, "load_trace"):
        return store.load_trace(trace_id)
    if hasattr(store, "get"):
        return store.get(trace_id)
    raise AttributeError("TraceStore must implement get_trace, load_trace, or get")


def create_app(
    runner: SuiteRunner | None = None,
    trace_store: TraceStore | None = None,
) -> FastAPI:
    active_runner = runner or MockSuiteRunner()
    store = trace_store or TraceStore()
    app = FastAPI(title="Agentic AI Suite")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    def _evaluate_tools(session_id: str, requested: list[str] | None, approved: list[str] | None) -> list[dict[str, Any]]:
        tools = requested or ["youtube_transcript"]
        approved_set = set(approved or [])
        decisions = [
            evaluate_tool_call(
                session_id=session_id,
                tool_name=tool_name,
                approved_tools=approved_set,
                policy=DEFAULT_POLICY,
            )
            for tool_name in tools
        ]
        denied = next((d for d in decisions if d.status == ApprovalStatus.DENIED), None)
        if denied is not None:
            raise HTTPException(status_code=403, detail=denied.reason)
        return [asdict(d) for d in decisions]

    @app.post("/analyze", response_model=AnalyzeResponse)
    def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
        trace_id = f"tr_{uuid4().hex[:12]}"
        approved_calls = getattr(req, "approved_tool_calls", None)
        if approved_calls is None:
            approved_calls = getattr(req, "approved_tools", None)

        decisions = _evaluate_tools(req.session_id, req.requested_tools, approved_calls)
        is_pending = any(d["status"] == _status_value(ApprovalStatus.PENDING_HUMAN) for d in decisions)

        response = AnalyzeResponse(
            trace_id=trace_id,
            session_id=req.session_id,
            status=_status_value(ApprovalStatus.PENDING_HUMAN) if is_pending else "completed",
            summary=None if is_pending else active_runner.run_youtube(req.youtube_url),
            decisions=decisions,
        )
        _persist_trace(store, trace_id, response.model_dump())
        return response

    @app.post("/finance", response_model=AnalyzeResponse)
    def finance(req: FinanceRequest) -> AnalyzeResponse:
        trace_id = f"tr_{uuid4().hex[:12]}"
        approved_calls = getattr(req, "approved_tool_calls", None)
        if approved_calls is None:
            approved_calls = getattr(req, "approved_tools", None)

        decisions = _evaluate_tools(
            req.session_id,
            req.requested_tools or ["finance_quote"],
            approved_calls,
        )
        is_pending = any(d["status"] == _status_value(ApprovalStatus.PENDING_HUMAN) for d in decisions)

        response = AnalyzeResponse(
            trace_id=trace_id,
            session_id=req.session_id,
            status=_status_value(ApprovalStatus.PENDING_HUMAN) if is_pending else "completed",
            summary=None if is_pending else active_runner.run_finance(req.symbol.upper()),
            decisions=decisions,
        )
        _persist_trace(store, trace_id, response.model_dump())
        return response

    @app.get("/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        record = _load_trace(store, trace_id)
        if record is None:
            raise HTTPException(status_code=404, detail="trace_not_found")
        return record

    return app
