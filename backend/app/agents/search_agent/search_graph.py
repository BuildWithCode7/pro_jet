from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import interrupt

from app.agents.search_agent.search_nodes import SearchNodes
from app.agents.search_agent.search_state import SearchState


def _route_after_parse(state: SearchState) -> str:
    """Route to clarification interrupt when query has no item clues."""
    if state.get("clarifying_question"):
        return "ask_clarification"
    return "execute_search"


# ===================================
# Structured Search Agent Graph
# ===================================


def build_search_graph(nodes: SearchNodes, checkpointer=None):
    """
    Constructs the LangGraph Product Search & Availability Agent:
    parse_query -> (ask_clarification(interrupt) | execute_search) -> compose_answer -> END
    """
    builder = StateGraph(SearchState)

    async def parse_query(state: SearchState) -> dict[str, Any]:
        return await nodes.parse_query_node(state)

    async def ask_clarification(state: SearchState) -> dict[str, Any]:
        question = (
            state.get("clarifying_question")
            or "What product, size, or color are you looking for?"
        )
        answer = interrupt({"type": "clarification_needed", "question": question})
        details = answer if isinstance(answer, dict) else {"product_details": str(answer)}
        extra_text = " ".join(str(v) for v in details.values()).strip()
        combined = f"{state.get('user_query', '')} {extra_text}".strip()
        return {
            "messages": [HumanMessage(content=extra_text)] if extra_text else [],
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


# ===================================
# Crash-Course ReAct ToolNode Graph
# ===================================


def make_search_tool_graph(
    chat_model: BaseChatModel,
    tools: Sequence[Any],
    checkpointer=None,
):
    """
    Build a LangGraph ReAct agent using ToolNode + tools_condition
    (matching 1-BasicChatbot, 2-HumanAssistance, and 3-Debugging/agent.py).
    """
    llm_with_tools = chat_model.bind_tools(tools)

    async def tool_calling_llm(state: MessagesState):
        response = await llm_with_tools.ainvoke(state["messages"])
        return {"messages": [response]}

    builder = StateGraph(MessagesState)
    builder.add_node("tool_calling_llm", tool_calling_llm)
    builder.add_node("tools", ToolNode(list(tools)))

    builder.add_edge(START, "tool_calling_llm")
    builder.add_conditional_edges("tool_calling_llm", tools_condition)
    builder.add_edge("tools", "tool_calling_llm")

    if checkpointer is not None:
        return builder.compile(checkpointer=checkpointer)
    return builder.compile()
