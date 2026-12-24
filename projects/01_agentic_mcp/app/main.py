from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.agent_service import SuiteRunner, build_runner
from app.policy_gate import evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus
from app.trace_store import TraceStore


class FinanceRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    session_id: str = Field(min_length=1, max_length=128)
    requested_tools: list[str] = Field(default_factory=lambda: ["finance_quote"])
    approved_tool_calls: list[str] = Field(default_factory=list)


def create_app(
    runner: SuiteRunner | None = None,
    db_path: str | Path = ":memory:",
) -> FastAPI:
    app = FastAPI(title="Agentic AI Suite + MCP", version="0.2.0")
    suite_runner = runner or build_runner()
    store = TraceStore(db_path=db_path)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict:
        trace = store.get_trace(trace_id)
        if not trace:
            raise HTTPException(status_code=404, detail="trace_not_found")
        return trace

    @app.post("/analyze", response_model=AnalyzeResponse)
    def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
        trace_id = f"trc_{uuid.uuid4().hex[:12]}"
        decisions = [
            evaluate_tool_call(
                session_id=req.session_id,
                tool_name=tool,
                approved_tools=req.approved_tool_calls,
            )
            for tool in req.requested_tools
        ]
        decisions_dump = [d.model_dump(mode="json") for d in decisions]

        if any(d.status == ApprovalStatus.DENIED for d in decisions):
            store.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                youtube_url=str(req.youtube_url),
                status=ApprovalStatus.DENIED.value,
                decisions=decisions_dump,
                summary=None,
            )
            raise HTTPException(
                status_code=403,
                detail={"trace_id": trace_id, "decisions": decisions_dump},
            )

        if any(d.status == ApprovalStatus.PENDING_HUMAN for d in decisions):
            store.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                youtube_url=str(req.youtube_url),
                status=ApprovalStatus.PENDING_HUMAN.value,
                decisions=decisions_dump,
                summary=None,
            )
            return AnalyzeResponse(
                session_id=req.session_id,
                trace_id=trace_id,
                status=ApprovalStatus.PENDING_HUMAN.value,
                summary=None,
                decisions=decisions,
            )

        summary = suite_runner.run_youtube(str(req.youtube_url))
        store.save_trace(
            trace_id=trace_id,
            session_id=req.session_id,
            youtube_url=str(req.youtube_url),
            status="completed",
            decisions=decisions_dump,
            summary=summary,
        )
        return AnalyzeResponse(
            session_id=req.session_id,
            trace_id=trace_id,
            status="completed",
            summary=summary,
            decisions=decisions,
        )

    @app.post("/finance", response_model=AnalyzeResponse)
    def finance(req: FinanceRequest) -> AnalyzeResponse:
        trace_id = f"trc_{uuid.uuid4().hex[:12]}"
        symbol = req.symbol.strip().upper()
        decisions = [
            evaluate_tool_call(
                session_id=req.session_id,
                tool_name=tool,
                approved_tools=req.approved_tool_calls,
            )
            for tool in req.requested_tools
        ]
        decisions_dump = [d.model_dump(mode="json") for d in decisions]

        if any(d.status == ApprovalStatus.DENIED for d in decisions):
            store.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                youtube_url=f"finance://{symbol}",
                status=ApprovalStatus.DENIED.value,
                decisions=decisions_dump,
                summary=None,
            )
            raise HTTPException(
                status_code=403,
                detail={"trace_id": trace_id, "decisions": decisions_dump},
            )

        if any(d.status == ApprovalStatus.PENDING_HUMAN for d in decisions):
            store.save_trace(
                trace_id=trace_id,
                session_id=req.session_id,
                youtube_url=f"finance://{symbol}",
                status=ApprovalStatus.PENDING_HUMAN.value,
                decisions=decisions_dump,
                summary=None,
            )
            return AnalyzeResponse(
                session_id=req.session_id,
                trace_id=trace_id,
                status=ApprovalStatus.PENDING_HUMAN.value,
                summary=None,
                decisions=decisions,
            )

        summary = suite_runner.run_finance(symbol)
        store.save_trace(
            trace_id=trace_id,
            session_id=req.session_id,
            youtube_url=f"finance://{symbol}",
            status="completed",
            decisions=decisions_dump,
            summary=summary,
        )
        return AnalyzeResponse(
            session_id=req.session_id,
            trace_id=trace_id,
            status="completed",
            summary=summary,
            decisions=decisions,
        )

    return app


app = create_app(db_path="traces.db")
