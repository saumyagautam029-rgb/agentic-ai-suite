from __future__ import annotations

from dataclasses import asdict
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from app.agent_service import MockSuiteRunner, SuiteRunner
from app.policy_gate import DEFAULT_POLICY, evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus, FinanceRequest
from app.trace_store import TraceStore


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

    @app.post("/analyze", response_model=AnalyzeResponse)
    def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
        trace_id = f"tr_{uuid4().hex[:12]}"
        requested_tools = req.requested_tools or ["youtube_transcript"]
        approved_tools = set(req.approved_tool_calls or [])

        decisions = [
            evaluate_tool_call(
                session_id=req.session_id,
                tool_name=tool_name,
                approved_tools=approved_tools,
                policy=DEFAULT_POLICY,
            )
            for tool_name in requested_tools
        ]

        if any(d.status == ApprovalStatus.DENIED for d in decisions):
            denied = next(d for d in decisions if d.status == ApprovalStatus.DENIED)
            raise HTTPException(status_code=403, detail=denied.reason)

        if any(d.status == ApprovalStatus.PENDING_HUMAN for d in decisions):
            response = AnalyzeResponse(
                trace_id=trace_id,
                session_id=req.session_id,
                status=ApprovalStatus.PENDING_HUMAN.value,
                summary=None,
                decisions=[asdict(d) for d in decisions],
            )
            store.save_trace(trace_id=trace_id, payload=response.model_dump())
            return response

        summary = active_runner.run_youtube(req.youtube_url)
        response = AnalyzeResponse(
            trace_id=trace_id,
            session_id=req.session_id,
            status="completed",
            summary=summary,
            decisions=[asdict(d) for d in decisions],
        )
        store.save_trace(trace_id=trace_id, payload=response.model_dump())
        return response

    @app.post("/finance", response_model=AnalyzeResponse)
    def finance(req: FinanceRequest) -> AnalyzeResponse:
        trace_id = f"tr_{uuid4().hex[:12]}"
        requested_tools = req.requested_tools or ["finance_quote"]
        approved_tools = set(req.approved_tool_calls or [])

        decisions = [
            evaluate_tool_call(
                session_id=req.session_id,
                tool_name=tool_name,
                approved_tools=approved_tools,
                policy=DEFAULT_POLICY,
            )
            for tool_name in requested_tools
        ]

        if any(d.status == ApprovalStatus.DENIED for d in decisions):
            denied = next(d for d in decisions if d.status == ApprovalStatus.DENIED)
            raise HTTPException(status_code=403, detail=denied.reason)

        if any(d.status == ApprovalStatus.PENDING_HUMAN for d in decisions):
            response = AnalyzeResponse(
                trace_id=trace_id,
                session_id=req.session_id,
                status=ApprovalStatus.PENDING_HUMAN.value,
                summary=None,
                decisions=[asdict(d) for d in decisions],
            )
            store.save_trace(trace_id=trace_id, payload=response.model_dump())
            return response

        summary = active_runner.run_finance(req.symbol.upper())
        response = AnalyzeResponse(
            trace_id=trace_id,
            session_id=req.session_id,
            status="completed",
            summary=summary,
            decisions=[asdict(d) for d in decisions],
        )
        store.save_trace(trace_id=trace_id, payload=response.model_dump())
        return response

    @app.get("/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        record = store.get_trace(trace_id)
        if record is None:
            raise HTTPException(status_code=404, detail="trace_not_found")
        return record

    return app
