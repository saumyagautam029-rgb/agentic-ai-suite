from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.agents.orchestrator import AgentOrchestrator
from app.db.repository import (
    get_session_history,
    list_pending_approvals,
    resolve_approval,
)
from app.llm.planner import build_task_plan
from app.mcp.registry import RegisteredTool, ToolRegistry
from app.mcp.search_adapter import MCPSearchAdapter
from app.schemas.agent import (
    AgentRunRequest,
    AgentRunResponse,
    ApprovalRequest,
    ApprovalStatus,
)

router = APIRouter()


def _run_web_search(args: dict[str, object]) -> dict[str, object]:
    query = str(args.get("query", ""))
    raw_limit = args.get("limit", 5)
    limit = raw_limit if isinstance(raw_limit, int) and raw_limit > 0 else 5
    res = MCPSearchAdapter().search(query, limit=limit)
    return {
        "query": res.query,
        "results": res.results,
        "provider": res.provider,
        "used_fallback": res.used_fallback,
        "error": res.error,
    }


_registry = ToolRegistry()
_registry.register(
    RegisteredTool(
        name="web_search",
        description="Search public sources via MCP HTTP adapter with stub fallback.",
        handler=_run_web_search,
    )
)
_registry.register(
    RegisteredTool(
        name="delete_record",
        description="High-risk destructive record deletion tool.",
        handler=lambda args: {"deleted": False},
    )
)
_orchestrator = AgentOrchestrator(_registry)


class AgentExecutePayload(AgentRunRequest):
    """Optional tool routing and LLM planning fields for API-level testing."""

    planned_tool: str | None = None
    tool_arguments: dict[str, object] | None = None
    use_llm: bool = False


class ApprovalDecisionPayload(BaseModel):
    """Payload to approve or reject a paused HITL action."""

    decision: ApprovalStatus


@router.get("/health")
def health_check() -> dict[str, str]:
    """Basic readiness probe."""
    return {"status": "ok"}


@router.get("/tools")
def list_tools() -> list[dict[str, object]]:
    """Inspect registered tools and their policy risk tiers."""
    return _registry.list_tools()


@router.post("/agent/run", response_model=AgentRunResponse)
def run_agent(payload: AgentExecutePayload) -> AgentRunResponse:
    """Execute an agent run with policy enforcement and SQLite persistence."""
    merged_metadata: dict[str, object] = dict(payload.metadata or {})
    if payload.use_llm:
        plan = build_task_plan(payload.prompt, use_llm=True)
        merged_metadata["llm_plan"] = {
            "provider": plan.provider,
            "model": plan.model,
            "used_fallback": plan.used_fallback,
            "error": plan.error,
            "summary": plan.summary,
        }

    request = AgentRunRequest(
        session_id=payload.session_id,
        prompt=payload.prompt,
        agent_name=payload.agent_name,
        metadata=merged_metadata,
    )
    return _orchestrator.run(
        request,
        planned_tool=payload.planned_tool,
        tool_arguments=dict(payload.tool_arguments) if payload.tool_arguments else None,
    )


@router.get("/sessions/{session_id}/history")
def session_history(
    session_id: str,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, object]]:
    """Retrieve persisted runs for a session."""
    return get_session_history(session_id=session_id, limit=limit)


@router.get("/approvals/pending", response_model=list[ApprovalRequest])
def pending_approvals(session_id: str | None = None) -> list[ApprovalRequest]:
    """List pending human-in-the-loop approval requests."""
    return list_pending_approvals(session_id=session_id)


@router.post("/approvals/{approval_id}/resolve")
def resolve_approval_endpoint(
    approval_id: str,
    payload: ApprovalDecisionPayload,
) -> dict[str, object]:
    """Approve or reject a pending action."""
    if payload.decision == ApprovalStatus.PENDING:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")

    updated = resolve_approval(approval_id=approval_id, new_status=payload.decision)
    if not updated:
        raise HTTPException(status_code=404, detail="Pending approval not found.")

    return {"approval_id": approval_id, "status": payload.decision.value}
