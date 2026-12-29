# Agentic AI Suite + MCP — Requirements (v0.1 Baseline)

## Overview
Multi-agent AI platform built with FastAPI, SQLite, Agno, Groq, and MCP, enforcing policy checks, human-in-the-loop (HITL) approvals, session memory, and execution traces.

## Functional Requirements
- Accept tasks via FastAPI endpoints and persist session/approval/history state.
- Enforce tool permissions through a code-level policy engine before execution.
- Support MCP tool integration with safe local fallback (`MCP_SEARCH_URL` optional).
- Provide execution visibility across runs, tool calls, and approval decisions.

## Non-Functional Requirements
- Test-driven baseline verified with `pytest`.
- No hardcoded secrets; API keys read from environment/secret managers.
- Clean Git history with reproducible local runs.
