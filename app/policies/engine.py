from dataclasses import dataclass

from app.schemas.agent import RiskLevel


@dataclass(frozen=True)
class PolicyDecision:
    """Outcome of evaluating a tool or MCP call against runtime policy."""

    allowed: bool
    requires_approval: bool
    risk_level: RiskLevel
    reason: str


DEFAULT_TOOL_RISK_MAP: dict[str, RiskLevel] = {
    "web_search": RiskLevel.LOW,
    "read_file": RiskLevel.LOW,
    "list_sessions": RiskLevel.LOW,
    "mcp_query": RiskLevel.MEDIUM,
    "write_report": RiskLevel.MEDIUM,
    "delete_record": RiskLevel.HIGH,
    "send_external_email": RiskLevel.HIGH,
    "execute_shell": RiskLevel.HIGH,
}


class PolicyEngine:
    """Deterministic guardrails for agent and MCP tool invocations."""

    def __init__(
        self,
        tool_risk_map: dict[str, RiskLevel] | None = None,
        *,
        approve_medium_risk: bool = False,
    ) -> None:
        self._risk_map = dict(DEFAULT_TOOL_RISK_MAP)
        if tool_risk_map:
            self._risk_map.update(tool_risk_map)
        self._approve_medium_risk = approve_medium_risk

    def classify_tool(self, tool_name: str) -> RiskLevel:
        """Return the configured risk tier for a tool; unknown tools default to HIGH."""
        return self._risk_map.get(tool_name, RiskLevel.HIGH)

    def evaluate(self, tool_name: str) -> PolicyDecision:
        """Decide whether a tool may run now or must wait for human approval."""
        risk = self.classify_tool(tool_name)

        if risk == RiskLevel.LOW:
            return PolicyDecision(
                allowed=True,
                requires_approval=False,
                risk_level=risk,
                reason="Low-risk read/search action permitted automatically.",
            )

        if risk == RiskLevel.MEDIUM and not self._approve_medium_risk:
            return PolicyDecision(
                allowed=True,
                requires_approval=False,
                risk_level=risk,
                reason="Medium-risk action permitted under current policy.",
            )

        return PolicyDecision(
            allowed=False,
            requires_approval=True,
            risk_level=risk,
            reason=f"Tool '{tool_name}' classified as {risk.value}-risk; human approval required.",
        )