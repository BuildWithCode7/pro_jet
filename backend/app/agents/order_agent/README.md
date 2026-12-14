# Agent #2 — Order Tracking & Cancellation Agent (`order_agent`)

LangGraph agent built in the `Agentic-LanggraphCrash-course` style (`MessagesState`, `@tool`, `ToolNode`, `interrupt()` confirmation, and `MemorySaver`).

- `state.py` / `schemas.py` — `OrderState(MessagesState)` and structured `OrderQuery` / `OrderAgentResponse` models.
- `order_service.py` — Simple SQLAlchemy helpers to find/list orders and cancel eligible orders while restoring product stock.
- `tools.py` — `@tool` tools (`track_order_tool`, `list_orders_tool`, `cancel_order_tool`, `human_assistance`).
- `nodes.py` / `graph.py` — Three-step graph (`parse_query -> (ask_details | ask_confirmation | execute_order) -> compose_answer`) + ReAct `ToolNode` graph.
- `routes.py` — Exposes `POST /api/v1/agents/orders`.
