from __future__ import annotations

import uuid
from typing import Callable

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.policy_gate import evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus

AnalyzerFn = Callable[[str], str]


def default_analyzer(url: str) -> str:
    # Replace with Agno/Groq runner in agent_service.py; kept deterministic for wiring.
    return f"Queued analysis for {url}"


def create_app(analyzer: AnalyzerFn = default_analyzer) -> FastAPI:
    app = FastAPI(title="Agentic AI Suite + MCP", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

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

        if any(d.status == ApprovalStatus.DENIED for d in decisions):
            raise HTTPException(
                status_code=403,
                detail={"trace_id": trace_id, "decisions": [d.model_dump() for d in decisions]},
            )

        if any(d.status == ApprovalStatus.PENDING_HUMAN for d in decisions):
            return AnalyzeResponse(
                session_id=req.session_id,
                trace_id=trace_id,
                status=ApprovalStatus.PENDING_HUMAN.value,
                summary=None,
                decisions=decisions,
            )

        summary = analyzer(str(req.youtube_url))
        return AnalyzeResponse(
            session_id=req.session_id,
            trace_id=trace_id,
            status="completed",
            summary=summary,
            decisions=decisions,
        )

    return app


class ErrorDetail(BaseModel):
    trace_id: str
    decisions: list[dict]


app = create_app()
