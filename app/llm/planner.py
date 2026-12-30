from __future__ import annotations

from dataclasses import dataclass

from app.llm.groq_client import GroqClient


@dataclass(frozen=True)
class PlanResult:
    summary: str
    provider: str
    model: str
    used_fallback: bool
    error: str | None = None


def build_task_plan(
    prompt: str,
    *,
    use_llm: bool = False,
    client: GroqClient | None = None,
) -> PlanResult:
    cleaned = prompt.strip()
    if not use_llm:
        return PlanResult(
            summary=f"[deterministic-plan] {cleaned}",
            provider="local-planner",
            model="none",
            used_fallback=False,
        )

    llm = client or GroqClient()
    res = llm.generate(
        prompt=cleaned,
        system_prompt="Return a concise 2-3 step execution plan for this task.",
    )
    return PlanResult(
        summary=res.content,
        provider=res.provider,
        model=res.model,
        used_fallback=res.used_fallback,
        error=res.error,
    )
