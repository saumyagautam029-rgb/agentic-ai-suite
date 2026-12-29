from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    """Execution risk classification for tool calls and agent actions."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ApprovalStatus(str, Enum):
    """Lifecycle state of a human-in-the-loop approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class AgentRunRequest(BaseModel):
    """Payload for executing an agent task."""

    session_id: str = Field(..., min_length=1, max_length=128)
    prompt: str = Field(..., min_length=1, max_length=8000)
    agent_name: str = Field(default="researcher", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolCallRecord(BaseModel):
    """Structured record of a single tool or MCP invocation."""

    tool_name: str
    risk_level: RiskLevel = RiskLevel.LOW
    requires_approval: bool = False
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: Any = None


class ApprovalRequest(BaseModel):
    """Record representing a paused action awaiting human review."""

    approval_id: str
    session_id: str
    tool_name: str
    risk_level: RiskLevel
    status: ApprovalStatus = ApprovalStatus.PENDING
    reason: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentRunResponse(BaseModel):
    """Standardized response returned by the agent orchestration layer."""

    session_id: str
    agent_name: str
    status: str
    output: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    pending_approvals: list[ApprovalRequest] = Field(default_factory=list)