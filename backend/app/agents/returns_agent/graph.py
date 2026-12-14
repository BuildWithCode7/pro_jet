from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import interrupt

from app.agents.returns_agent.nodes import ReturnsNodes
from app.agents.returns_agent.state import ReturnState


def _route_after_parse(state: ReturnState) -> str:
    """Ask for order number or return submission confirmation before creating a return."""
    if state.get("clarifying_question"):
        return "ask_details"

    parsed = state.get("parsed_query") or {}
    clarifications = state.get("clarifications") or {}
    if parsed.get("intent") == "create_return" and parsed.get("order_number"):
        if not parsed.get("confirmed") and "confirmed" not in clarifications:
            return "ask_confirmation"

    return "execute_return"


def build_returns_graph(nodes: ReturnsNodes, checkpointer=None):
    """
    Construct the LangGraph Returns & Refund Policy Agent:
    parse_query -> (ask_details | ask_confirmation | execute_return) -> compose_answer -> END
    """
    builder = StateGraph(ReturnState)

    async def parse_query(state: ReturnState) -> dict[str, Any]:
        return await nodes.parse_query_node(state)

    async def ask_details(state: ReturnState) -> dict[str, Any]:
        question = state.get("clarifying_question") or "Please provide your order number (e.g. ORD-2026-1002)."
        answer = interrupt({"type": "clarification_needed", "question": question})
        details = answer if isinstance(answer, dict) else {"order_number": str(answer)}
        extra = " ".join(str(v) for v in details.values()).strip()
        return {
            "messages": [HumanMessage(content=extra)] if extra else [],
            "clarifications": {**(state.get("clarifications") or {}), **details},
            "user_query": f"{state.get('user_query', '')} {extra}".strip(),
            "clarifying_question": None,
        }

    async def ask_confirmation(state: ReturnState) -> dict[str, Any]:
        parsed = state.get("parsed_query") or {}
        ord_num = parsed.get("order_number", "")
        res_type = parsed.get("resolution_type", "refund")
        question = f"Please confirm: do you want to submit a {res_type} return request for order {ord_num}?"
        answer = interrupt({
            "type": "confirmation_required",
            "order_number": ord_num,
            "question": question,
        })
        details = answer if isinstance(answer, dict) else {"confirmed": "yes" in str(answer).lower() or "confirm" in str(answer).lower()}
        return {
            "clarifications": {**(state.get("clarifications") or {}), **details},
        }

    async def execute_return(state: ReturnState) -> dict[str, Any]:
        return await nodes.execute_return_node(state)

    async def compose_answer(state: ReturnState) -> dict[str, Any]:
        return await nodes.compose_answer_node(state)

    builder.add_node("parse_query", parse_query)
    builder.add_node("ask_details", ask_details)
    builder.add_node("ask_confirmation", ask_confirmation)
    builder.add_node("execute_return", execute_return)
    builder.add_node("compose_answer", compose_answer)

    builder.add_edge(START, "parse_query")
    builder.add_conditional_edges(
        "parse_query",
        _route_after_parse,
        {
            "ask_details": "ask_details",
            "ask_confirmation": "ask_confirmation",
            "execute_return": "execute_return",
        },
    )
    builder.add_edge("ask_details", "parse_query")
    builder.add_edge("ask_confirmation", "parse_query")
    builder.add_edge("execute_return", "compose_answer")
    builder.add_edge("compose_answer", END)

    return builder.compile(checkpointer=checkpointer) if checkpointer else builder.compile()


def make_returns_tool_graph(chat_model: BaseChatModel, tools: Sequence[Any], checkpointer=None):
    """Build a crash-course ToolNode + tools_condition ReAct agent for returns & refunds."""
    llm_with_tools = chat_model.bind_tools(tools)

    async def tool_calling_llm(state: MessagesState):
        return {"messages": [await llm_with_tools.ainvoke(state["messages"])]}

    builder = StateGraph(MessagesState)
    builder.add_node("tool_calling_llm", tool_calling_llm)
    builder.add_node("tools", ToolNode(list(tools)))
    builder.add_edge(START, "tool_calling_llm")
    builder.add_conditional_edges("tool_calling_llm", tools_condition)
    builder.add_edge("tools", "tool_calling_llm")
    return builder.compile(checkpointer=checkpointer) if checkpointer else builder.compile()
