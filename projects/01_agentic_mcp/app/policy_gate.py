from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.schemas import ApprovalStatus, ToolPolicyDecision


@dataclass(frozen=True)
class PolicyConfig:
    allowlist: frozenset[str]
    human_approval_required: frozenset[str]


DEFAULT_POLICY = PolicyConfig(
    allowlist=frozenset(
        {
            "youtube_transcript",
            "youtube_metadata",
            "finance_quote",
            "finance_news",
            "publish_summary",
            "delete_trace",
        }
    ),
    human_approval_required=frozenset({"publish_summary", "delete_trace"}),
)


def evaluate_tool_call(
    *,
    session_id: str,
    tool_name: str,
    approved_tools: Iterable[str] = (),
    policy: PolicyConfig = DEFAULT_POLICY,
) -> ToolPolicyDecision:
    approved_set = set(approved_tools)

    if tool_name not in policy.allowlist:
        return ToolPolicyDecision(
            tool_name=tool_name,
            status=ApprovalStatus.DENIED,
            reason="tool_not_allowlisted",
        )

    if tool_name in policy.human_approval_required and tool_name not in approved_set:
        return ToolPolicyDecision(
            tool_name=tool_name,
            status=ApprovalStatus.PENDING_HUMAN,
            reason="human_approval_required",
            approval_id=f"apr_{session_id}_{tool_name}",
        )

    return ToolPolicyDecision(
        tool_name=tool_name,
        status=ApprovalStatus.APPROVED,
        reason="policy_passed",
    )
