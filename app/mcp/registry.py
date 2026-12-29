from dataclasses import dataclass
from typing import Any, Callable

from app.core.exceptions import ApprovalRequiredError, ToolExecutionError
from app.core.logging import get_logger
from app.policies.engine import PolicyEngine
from app.schemas.agent import RiskLevel, ToolCallRecord

logger = get_logger(__name__)

ToolHandler = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True)
class RegisteredTool:
    """Metadata and callable handler for a registered tool or MCP action."""

    name: str
    description: str
    handler: ToolHandler
    risk_level: RiskLevel | None = None
    source: str = "local"


class ToolRegistry:
    """Central registry for local and MCP tools with policy enforcement."""

    def __init__(self, policy_engine: PolicyEngine | None = None) -> None:
        self._policy = policy_engine or PolicyEngine()
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        """Register or replace a tool by name."""
        self._tools[tool.name] = tool
        if tool.risk_level is not None:
            self._policy._risk_map[tool.name] = tool.risk_level

    def list_tools(self) -> list[dict[str, Any]]:
        """Return serializable metadata for all registered tools."""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "source": tool.source,
                "risk_level": self._policy.classify_tool(tool.name).value,
            }
            for tool in self._tools.values()
        ]

    def execute(self, tool_name: str, arguments: dict[str, Any] | None = None) -> ToolCallRecord:
        """Evaluate policy, invoke a registered tool, and return an audit record."""
        args = arguments or {}
        decision = self._policy.evaluate(tool_name)

        if decision.requires_approval:
            logger.warning(
                "Tool '%s' paused for approval: %s",
                tool_name,
                decision.reason,
            )
            raise ApprovalRequiredError(
                decision.reason,
                details={
                    "tool_name": tool_name,
                    "risk_level": decision.risk_level.value,
                    "arguments": args,
                },
            )

        tool = self._tools.get(tool_name)
        if tool is None:
            raise ToolExecutionError(f"Tool '{tool_name}' is not registered.")

        try:
            output = tool.handler(args)
        except Exception as exc:
            logger.exception("Tool '%s' failed during execution", tool_name)
            raise ToolExecutionError(
                f"Tool '{tool_name}' failed: {exc}",
                details={"tool_name": tool_name, "arguments": args},
            ) from exc

        return ToolCallRecord(
            tool_name=tool_name,
            risk_level=decision.risk_level,
            requires_approval=False,
            arguments=args,
            output=output,
        )
        