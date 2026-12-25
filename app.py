from __future__ import annotations

import inspect
from dataclasses import asdict
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from app.agent_service import MockSuiteRunner, SuiteRunner
from app.policy_gate import DEFAULT_POLICY, evaluate_tool_call
from app.schemas import AnalyzeRequest, AnalyzeResponse, ApprovalStatus, FinanceRequest
from app.trace_store import TraceStore


def _status_str(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _call_evaluate_tool_call(
    *,
    session_id: str,
    tool_name: str,
    approved_tools: list[str],
    policy: Any,
) -> Any:
    sig = inspect.signature(evaluate_tool_call)
    params = sig.parameters
    kwargs: dict[str, Any] = {"session_id": session_id, "tool_name": tool_name}

    if "approved_tools" in params:
        kwargs["approved_tools"] = approved_tools
    elif "approved_tool_calls" in params:
        kwargs["approved_tool_calls"] = approved_tools

    if "policy" in params:
        kwargs["policy"] = policy

    return evaluate_tool_call(**kwargs)


def _persist_trace(store: TraceStore, trace_id: str, payload: dict[str, Any]) -> None:
    for method_name in ("save_trace", "upsert_trace", "put_trace", "save", "put"):
        fn = getattr(store, method_name, None)
        if not callable(fn):
            continue
        params = inspect.signature(fn).parameters
        if "trace_id" in params and "payload" in params:
            fn(trace_id=trace_id, payload=payload)
            return
        if "record" in params:
            fn(record={"trace_id": trace_id, **payload})
            return
        try:
            fn(trace_id, payload)
            return
        except TypeError:
            fn(payload)
            return
    raise AttributeError("TraceStore has no compatible write method")


def _load_trace(store: TraceStore, trace_id: str) -> dict[str, Any] | None:
    for method_name in ("get_trace", "load_trace", "fetch_trace", "get", "load"):
        fn = getattr(store, method_name, None)
        if not callable(fn):
            continue
        try:
            result = fn(trace_id=trace_id)
        except TypeError:
            result = fn(trace_id)
        if result is None:
            return None
        if isinstance(result, dict):
            return result
        if hasattr(result, "model_dump"):
            return result.model_dump()
        if hasattr(result, "__dict__"):
            return dict(result.__dict__)
    raise AttributeError("TraceStore has no compatible read method")


def _decision_to_dict(decision: Any) -> dict[str, Any]:
    if isinstance(decision, dict):
        out = dict(decision)
    elif hasattr(decision, "model_dump"):
        out = decision.model_dump()
    else:
        out = asdict(decision)
    if "status" in out:
        out["status"] = _status_str(out["status"])
    return out


def _build_response(
    *,
    trace_id: str,
    session_id: str,
    status: str,
    summary: str | None,
    decisions: list[dict[str, Any]],
) -> AnalyzeResponse:
    fields = getattr(AnalyzeResponse, "model_fields", {})
    payload: dict[str, Any] = {
        "trace_id": trace_id,
        "session_id": session_id,
        "status": status,
        "summary": summary,
        "decisions": decisions,
    }
    filtered = {k: v for k, v in payload.items() if not fields or k in fields}
    return AnalyzeResponse(**filtered)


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

    def _run_gated_endpoint(
        *,
        session_id: str,
        requested_tools: list[str] | None,
        approved_tool_calls: list[str] | None,
        default_tool: str,
        execute_summary: Any,
    ) -> AnalyzeResponse:
        trace_id = f"tr_{uuid4().hex[:12]}"
        tools = list(requested_tools) if requested_tools else [default_tool]
        approved = list(approved_tool_calls) if approved_tool_calls else []

        raw_decisions = [
            _call_evaluate_tool_call(
                session_id=session_id,
                tool_name=tool_name,
                approved_tools=approved,
                policy=DEFAULT_POLICY,
            )
            for tool_name in tools
        ]
        decisions = [_decision_to_dict(d) for d in raw_decisions]

        denied = next(
            (d for d in decisions if d.get("status") == _status_str(ApprovalStatus.DENIED)),
            None,
        )
        if denied is not None:
            raise HTTPException(status_code=403, detail=denied.get("reason", "tool_denied"))

        is_pending = any(
            d.get("status") == _status_str(ApprovalStatus.PENDING_HUMAN) for d in decisions
        )
        if is_pending:
            response = _build_response(
                trace_id=trace_id,
                session_id=session_id,
                status=_status_str(ApprovalStatus.PENDING_HUMAN),
                summary=None,
                decisions=decisions,
            )
        else:
            response = _build_response(
                trace_id=trace_id,
                session_id=session_id,
                status="completed",
                summary=execute_summary(),
                decisions=decisions,
            )

        _persist_trace(store, trace_id, response.model_dump())
        return response

    @app.post("/analyze", response_model=AnalyzeResponse)
    def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
        approved = getattr(req, "approved_tool_calls", None)
        if approved is None:
            approved = getattr(req, "approved_tools", None)
        return _run_gated_endpoint(
            session_id=req.session_id,
            requested_tools=getattr(req, "requested_tools", None),
            approved_tool_calls=approved,
            default_tool="youtube_transcript",
            execute_summary=lambda: active_runner.run_youtube(req.youtube_url),
        )

    @app.post("/finance", response_model=AnalyzeResponse)
    def finance(req: FinanceRequest) -> AnalyzeResponse:
        approved = getattr(req, "approved_tool_calls", None)
        if approved is None:
            approved = getattr(req, "approved_tools", None)
        symbol = req.symbol.upper()
        return _run_gated_endpoint(
            session_id=req.session_id,
            requested_tools=getattr(req, "requested_tools", None),
            approved_tool_calls=approved,
            default_tool="finance_quote",
            execute_summary=lambda: active_runner.run_finance(symbol),
        )

    @app.get("/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict[str, Any]:
        record = _load_trace(store, trace_id)
        if record is None:
            raise HTTPException(status_code=404, detail="trace_not_found")
        return record

    return app
