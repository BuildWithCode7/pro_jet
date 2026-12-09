# Agent #1 — Product Search & Availability Agent (`search_agent`)

Self-contained, easy-to-read package for ShopSphere natural-language inventory and variant discovery.

## Backend Folder (`backend/app/agents/search_agent/`)

- `__init__.py` — Public exports for the Search Agent package.
- `search_state.py` — Typed `SearchState` dictionary shared across LangGraph nodes.
- `search_schemas.py` — Simple Pydantic models (`ProductSearchQuery`, `SearchAgentAnswer`, `ProductSearchMatch`).
- `product_search.py` — Readable inventory lookup helpers (`_clean_words`, `_has_whole_word`, `_match_size`, `_match_attribute`, `_evaluate_product`, `search_store_inventory`).
- `search_nodes.py` — Three clear workflow steps in `SearchNodes`: parse query, search DB, compose grounded answer.
- `search_graph.py` — Builds `build_search_graph` (`parse_query -> (ask_clarification | execute_search) -> compose_answer`).
- `api_schemas.py` — FastAPI request/response models (`SearchAgentRequest`, `SearchAgentResponse`).
- `routes.py` — FastAPI endpoint `POST /api/v1/agents/search`.
- `mock_handlers.py` — Offline fallback parser, trigger checker (`mock_is_product_search`), and answer synthesizer for `MockLLMProvider`.

## Co-Located UI & Related Integration Files

- Storefront UI folder (`frontend/app/search-agent/`):
  - `page.tsx` — Main `/search-agent` interactive search studio.
  - `_components/SearchSummaryCard.tsx` — Verdict badge, summary reply, and extracted filter pills.
  - `_components/SearchMatchCard.tsx` — Individual product match card with stock count and variant diffs.
- Support chat integration: `backend/app/agents/support_nodes.py` (`search_catalog_node`) & `backend/app/agents/support_graph.py`
- Dependency wiring: `backend/app/dependencies.py` (`get_search_graph`) & `backend/app/main.py`
- Automated end-to-end tests: `backend/tests/test_search_agent.py`
