# Agent #3 — Returns & Refund Policy Agent (`returns_agent`)

LangGraph agent built in the `Agentic-LanggraphCrash-course` style (`MessagesState`, `@tool`, `ToolNode`, `interrupt()` confirmation, and `MemorySaver`).

- `state.py` / `schemas.py` — `ReturnState(MessagesState)` and structured `ReturnQuery` / `ReturnAgentResponse` models.
- `return_service.py` — Policy & eligibility helpers checking order delivery status, item return window days, and creating `ReturnRequest` records.
- `tools.py` — `@tool` tools (`check_return_eligibility_tool`, `create_return_request_tool`, `get_return_policy_tool`, `human_assistance`).
- `nodes.py` / `graph.py` — Three-step graph (`parse_query -> (ask_details | ask_confirmation | execute_return) -> compose_answer`) + ReAct `ToolNode` graph.
- `routes.py` — Exposes `POST /api/v1/agents/returns`.
