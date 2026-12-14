# Agent #1 — Product Search & Availability Agent (`search_agent`)

Self-contained LangGraph package aligned with `Agentic-LanggraphCrash-course` (`MessagesState`, `@tool` + `ToolNode` + `tools_condition`, `interrupt()` / `Command(resume=...)`, and `MemorySaver()`).

## Backend Folder (`backend/app/agents/search_agent/`)

- `__init__.py` — Public exports for the Search Agent package.
- `search_state.py` — `SearchState(MessagesState)` tracking conversation `messages` + structured filters and inventory matches.
- `search_schemas.py` — Pydantic models (`ProductSearchQuery`, `SearchAgentAnswer`, `ProductSearchMatch`).
- `tools.py` — Crash-course `@tool` functions (`search_catalog_tool`, `search_products`, `human_assistance` using `interrupt()`).
- `product_search.py` — Readable inventory lookup helpers (`_clean_words`, `_has_whole_word`, `_match_size`, `_match_attribute`, `_evaluate_product`, `search_store_inventory`).
- `search_nodes.py` — Three clear workflow steps in `SearchNodes`: parse query, search DB, compose grounded answer.
- `search_graph.py` — Builds both `build_search_graph` (structured flow) and `make_search_tool_graph` (`ToolNode` + `tools_condition` ReAct loop).
- `api_schemas.py` — FastAPI request/response models (`SearchAgentRequest`, `SearchAgentResponse`).
- `routes.py` — FastAPI endpoint `POST /api/v1/agents/search`.
- `mock_handlers.py` — Offline fallback parser, trigger checker (`mock_is_product_search`), and answer synthesizer for `MockLLMProvider`.

## Related Multi-Agent & Studio Files

- Multi-Agent Supervisor (`Agents/multiaiagent.ipynb` pattern): `backend/app/agents/supervisor/`
- LangGraph Studio config (`3-Debugging/` pattern): `backend/langgraph.json` & `backend/app/agents/studio.py`
- LangChain `BaseChatModel` factory: `backend/app/llm/chat_model.py` & `backend/app/llm/factory.py`
- Storefront UI folder: `frontend/app/search-agent/` (`page.tsx` + `_components/`)
- Tests: `backend/tests/test_search_agent.py` & `backend/tests/test_langgraph_patterns.py`
