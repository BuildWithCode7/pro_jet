# Multi-Agent Supervisor (`supervisor`)

Follows the exact `SupervisorState` + `supervisor_agent` + worker + `router` loop from `Agentic-LanggraphCrash-course/Agents/multiaiagent.ipynb`.

## Specialist Workers Managed
1. `search_agent` — Product Search & Availability Agent ([search_agent/](../search_agent/README.md))
2. `order_agent` — Order Tracking & Cancellation Agent ([order_agent/](../order_agent/README.md))
3. `returns_agent` — Returns & Refund Policy Agent ([returns_agent/](../returns_agent/README.md))
4. `support_agent` — Customer Support KB & Escalation Agent ([support_nodes.py](../support_nodes.py))

## Files
- `state.py` — `SupervisorState(MessagesState)` shared across all agents.
- `nodes.py` — Plain factory functions (`make_supervisor_agent`, `make_search_worker`, `make_order_worker`, `make_returns_worker`, `make_support_worker`, `router`).
- `graph.py` — Compiles `supervisor <-> (search_agent | order_agent | returns_agent | support_agent) -> END`.
- `routes.py` — Exposes `POST /api/v1/agents/supervisor`.
