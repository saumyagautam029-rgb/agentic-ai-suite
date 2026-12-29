import uuid
from typing import Any

from app.core.exceptions import ApprovalRequiredError, ToolExecutionError
from app.core.logging import get_logger
from app.db.repository import create_approval_request, save_agent_run
from app.mcp.registry import ToolRegistry
from app.schemas.agent import (
    AgentRunRequest,
    AgentRunResponse,
    ApprovalRequest,
    ApprovalStatus,
    RiskLevel,
    ToolCallRecord,
)

logger = get_logger(__name__)


class AgentOrchestrator:
    """Coordinates agent execution, MCP tool calls, approvals, and persistence."""

    def __init__(self, tool_registry: ToolRegistry) -> None:
        self._registry = tool_registry

    def run(
        self,
        request: AgentRunRequest,
        *,
        planned_tool: str | None = None,
        tool_arguments: dict[str, Any] | None = None,
    ) -> AgentRunResponse:
        """Execute an agent request, enforcing policy and persisting results."""
        tool_calls: list[ToolCallRecord] = []
        pending_approvals: list[ApprovalRequest] = []
        status = "completed"
        output = ""

        if planned_tool:
            try:
                record = self._registry.execute(planned_tool, tool_arguments)
                tool_calls.append(record)
                output = f"[{request.agent_name}] Completed '{planned_tool}' successfully."
            except ApprovalRequiredError as exc:
                status = "awaiting_approval"
                approval = ApprovalRequest(
                    approval_id=str(uuid.uuid4()),
                    session_id=request.session_id,
                    tool_name=planned_tool,
                    risk_level=RiskLevel(exc.details.get("risk_level", RiskLevel.HIGH.value)),
                    status=ApprovalStatus.PENDING,
                    reason=exc.message,
                )
                create_approval_request(approval, payload=exc.details.get("arguments"))
                pending_approvals.append(approval)
                output = (
                    f"Action '{planned_tool}' requires human approval "
                    f"(approval_id={approval.approval_id})."
                )
            except ToolExecutionError as exc:
                status = "failed"
                output = f"Tool execution failed: {exc.message}"
        else:
            output = f"[{request.agent_name}] Processed prompt: {request.prompt}"

        save_agent_run(
            session_id=request.session_id,
            agent_name=request.agent_name,
            prompt=request.prompt,
            output=output,
            status=status,
            tool_calls=tool_calls,
        )

        logger.info(
            "Agent run finished | session_id=%s agent=%s status=%s",
            request.session_id,
            request.agent_name,
            status,
        )

        return AgentRunResponse(
            session_id=request.session_id,
            agent_name=request.agent_name,
            status=status,
            output=output,
            tool_calls=tool_calls,
            pending_approvals=pending_approvals,
        )