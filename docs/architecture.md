# Architecture (Baseline)

## Components
- **API Layer (FastAPI):** Request validation, routing, approvals, and health/metrics endpoints.
- **Orchestration & Agents:** Planner, Researcher, Executor, and Reviewer workflow (Agno + Groq).
- **MCP & Tool Registry:** Tool discovery and JSON-RPC HTTP adapter with stub fallbacks.
- **Policy & Approval Engine:** Code-level allowlist/denylist, validation, and HITL pause/resume.
- **Memory & Persistence:** SQLite storage for sessions, runs, tool calls, and audit events.

## Security Boundary
Models never bypass the policy engine to invoke tools directly.
