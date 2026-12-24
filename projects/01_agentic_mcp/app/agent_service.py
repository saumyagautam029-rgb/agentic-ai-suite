from __future__ import annotations

import os
from textwrap import dedent
from typing import Protocol


class SuiteRunner(Protocol):
    def run_youtube(self, youtube_url: str) -> str: ...
    def run_finance(self, symbol: str) -> str: ...


class MockSuiteRunner:
    """Zero-budget fallback for CI and offline tests."""

    def run_youtube(self, youtube_url: str) -> str:
        return f"[MOCK YouTube Agent] Analyzed transcript and timestamps for {youtube_url}"

    def run_finance(self, symbol: str) -> str:
        return f"[MOCK Finance Agent] Retrieved summary and key metrics for {symbol.upper()}"


class AgnoGroqSuiteRunner:
    """Production Agno + Groq runners using lazy imports so CI never needs API keys."""

    def __init__(self, model_id: str = "openai/gpt-oss-120b") -> None:
        self.model_id = model_id

    def _require_key(self) -> None:
        if not os.getenv("GROQ_API_KEY"):
            raise RuntimeError("GROQ_API_KEY is not configured")

    def run_youtube(self, youtube_url: str) -> str:
        self._require_key()
        from agno.agent import Agent
        from agno.models.groq import Groq
        from agno.tools.youtube import YouTubeTools

        agent = Agent(
            name="YouTube Agent",
            model=Groq(id=self.model_id),
            tools=[YouTubeTools()],
            markdown=True,
            instructions=dedent(
                """\
                You are an expert YouTube content analyst.
                Break down the video into:
                1. Video Overview
                2. Key Timestamps & Summaries
                3. Actionable Takeaways
                """
            ),
        )
        return str(agent.run(f"Analyze this video with timestamps: {youtube_url}").content)

    def run_finance(self, symbol: str) -> str:
        self._require_key()
        from agno.agent import Agent
        from agno.models.groq import Groq
        from agno.tools.yfinance import YFinanceTools

        agent = Agent(
            name="Finance Agent",
            model=Groq(id=self.model_id),
            tools=[YFinanceTools(stock_price=True, company_info=True, stock_news=True)],
            markdown=True,
            instructions="Provide a concise, factual snapshot with price, key metrics, and recent news.",
        )
        return str(agent.run(f"Summarize stock metrics and latest news for {symbol.upper()}").content)


def build_runner() -> SuiteRunner:
    if os.getenv("USE_MOCK_ANALYZER", "1") == "1" or not os.getenv("GROQ_API_KEY"):
        return MockSuiteRunner()
    return AgnoGroqSuiteRunner()
