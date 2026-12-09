from typing import Any
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.search_agent.search_nodes import SearchNodes
from app.agents.search_agent.search_state import SearchState


def _route_after_parse(state: SearchState) -> str:
    if state.get("clarifying_question"):
        return "ask_clarification"
    return "execute_search"


def build_search_graph(nodes: SearchNodes, checkpointer=None):
    """
    Constructs the LangGraph Product Search & Availability Agent:
    parse_query -> (ask_clarification(interrupt) | execute_search) -> compose_answer -> END
    """
    builder = StateGraph(SearchState)

    async def parse_query(state: SearchState) -> dict[str, Any]:
        return await nodes.parse_query_node(state)

    async def ask_clarification(state: SearchState) -> dict[str, Any]:
        answer = interrupt({
            "type": "clarification_needed",
            "question": state.get("clarifying_question") or "What product, size, or color are you looking for?",
        })
        details = answer if isinstance(answer, dict) else {"product_details": str(answer)}
        combined = f"{state.get('user_query', '')} {' '.join(str(v) for v in details.values())}".strip()
        return {
            "clarifications": {**(state.get("clarifications") or {}), **details},
            "user_query": combined,
            "clarifying_question": None,
        }

    async def execute_search(state: SearchState) -> dict[str, Any]:
        return await nodes.execute_search_node(state)

    async def compose_answer(state: SearchState) -> dict[str, Any]:
        return await nodes.compose_answer_node(state)

    builder.add_node("parse_query", parse_query)
    builder.add_node("ask_clarification", ask_clarification)
    builder.add_node("execute_search", execute_search)
    builder.add_node("compose_answer", compose_answer)

    builder.add_edge(START, "parse_query")
    builder.add_conditional_edges(
        "parse_query",
        _route_after_parse,
        {"ask_clarification": "ask_clarification", "execute_search": "execute_search"},
    )
    builder.add_edge("ask_clarification", "parse_query")
    builder.add_edge("execute_search", "compose_answer")
    builder.add_edge("compose_answer", END)

    if checkpointer is not None:
        return builder.compile(checkpointer=checkpointer)
    return builder.compile()
