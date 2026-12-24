from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field, HttpUrl


class ApprovalStatus(str, Enum):
    APPROVED = "approved"
    DENIED = "denied"
    PENDING_HUMAN = "pending_human"


class AnalyzeRequest(BaseModel):
    youtube_url: HttpUrl
    session_id: str = Field(min_length=1, max_length=128)
    requested_tools: list[str] = Field(default_factory=lambda: ["youtube_transcript"])
    approved_tool_calls: list[str] = Field(default_factory=list)


class ToolPolicyDecision(BaseModel):
    tool_name: str
    status: ApprovalStatus
    reason: str
    approval_id: str | None = None


class AnalyzeResponse(BaseModel):
    session_id: str
    trace_id: str
    status: str
    summary: str | None = None
    decisions: list[ToolPolicyDecision] = Field(default_factory=list)
