from __future__ import annotations

import uuid
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException

from app.policy_gate import evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus
from app.trace_store import TraceStore

AnalyzerFn = Callable[[str], str]


def default_analyzer(url: str) -> str:
    return f"Queued analysis for {url}"


def create_app(
    analyzer: AnalyzerFn = default_analyzer,
    db_path: str | Path = ":memory:",
) -> FastAPI:
    app = FastAPI(title="Agentic AI Suite + MCP", version="0.1.0")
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

        summary = analyzer(str(req.youtube_url))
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

    return app


app = create_app(db_path="traces.db")
