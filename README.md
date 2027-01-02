## Architecture & Verified Metrics (Project 01: Agentic AI Suite)

- **Runtime:** Python 3.15, FastAPI, Streamlit, SQLAlchemy 2.0, SQLite (WAL mode)
- **Persistence & Alignment:** Dual-schema compatibility (`agent_runs`, `approval_requests` legacy tables + normalized ORM models `SessionRecord`, `MessageRecord`, `AgentRunRecord`, `ToolCallRecord`, `ApprovalRecord`, `AuditLogRecord`)
- **HITL Safety:** Risk-gated tool execution (`requires_approval`, pending approval queue, atomic approve/reject resolution)
- **Resilience:** Offline-safe fallbacks for Groq planner and MCP search (`MCP_SEARCH_URL` unset -> `local-stub`)
- **Test Suite:** `15/15` passing via `python -m pytest -v` (API, HITL lifecycle, DB alignment, ORM schema, Groq/MCP fallbacks)
