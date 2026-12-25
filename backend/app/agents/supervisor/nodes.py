from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.tracing import step, observation, update
from app.agents.order_agent.nodes import OrderNodes
from app.agents.returns_agent.nodes import ReturnsNodes
from app.agents.search_agent.search_nodes import SearchNodes
from app.agents.search_agent.shopping import direct_query
from app.agents.supervisor.state import SupervisorState
from app.agents.support_nodes import SupportNodes
from app.llm.base import LLMService
from app.tools.arxiv import parse_command, research_reply, ResearchError


# ===================================
# Supervisor Decision Chain
# ===================================


def create_supervisor_chain(chat_model: BaseChatModel):
    """Create a simple supervisor prompt chain matching multiaiagent.ipynb."""
    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are a supervisor managing ShopSphere customer agents:\n"
            "1. search_agent - Product search, catalog availability, sizes, colors, prices, and stock\n"
            "2. order_agent - Track shipments (ORD-...), list customer orders, or cancel undelivered orders\n"
            "3. returns_agent - Check return/refund window eligibility, explain return policy, or start return/replacement\n"
            "4. support_agent - General account, billing disputes, SLA, and knowledge base questions\n\n"
            "Current state:\n"
            "- Task complete: {task_complete}\n"
            "- Has final reply: {has_reply}\n\n"
            "Respond with ONLY the agent name (search_agent/order_agent/returns_agent/support_agent) or 'DONE'.",
        ),
        ("human", "{task}"),
    ])
    return prompt | chat_model


# ===================================
# Supervisor & Specialist Workers
# ===================================


def make_supervisor_agent(chat_model: BaseChatModel):
    """Supervisor decides which specialist agent runs next, or finishes when done."""
    chain = create_supervisor_chain(chat_model)

    async def supervisor_agent(state: SupervisorState) -> dict[str, Any]:
        messages = state.get("messages") or []
        last_human = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
        task = state.get("current_task") or (str(last_human.content) if last_human else "")

        has_reply = bool(state.get("final_reply"))
        task_complete = bool(state.get("task_complete"))

        if task_complete or has_reply:
            return {
                "messages": [AIMessage(content="Supervisor: Task complete.")],
                "next_agent": "end",
                "current_task": task,
            }

        if direct_query(task, state.get("last_search")):
            return {"next_agent": "search_agent", "current_task": task}
        if parse_command(task):
            return {"next_agent": "research_agent", "current_task": task}

        model = getattr(chat_model, "model_name", None) or getattr(chat_model, "model", None)
        with observation("route-request", "generation", model=model,
                         input={"message_chars": len(task)}) as span:
            decision = await chain.ainvoke({
                "task": task,
                "task_complete": task_complete,
                "has_reply": has_reply,
            })
            usage = getattr(decision, "usage_metadata", None) or {}
            tokens = {key: usage[key + "_tokens"] for key in ("input", "output") if key + "_tokens" in usage}
            choice = str(decision.content).strip().lower()
            allowed = {"search_agent", "returns_agent", "order_agent", "support_agent", "done"}
            update(span, usage_details=tokens or None, output={"route": choice if choice in allowed else "other"})
        decision_text = str(decision.content).strip().lower()

        if "done" in decision_text:
            next_agent = "end"
            notice = "Supervisor: All tasks complete."
        elif "return" in decision_text:
            next_agent = "returns_agent"
            notice = "Supervisor: Assigning request to Returns & Refund Policy Agent."
        elif "order" in decision_text:
            next_agent = "order_agent"
            notice = "Supervisor: Assigning request to Order Tracking & Cancellation Agent."
        elif "search" in decision_text:
            next_agent = "search_agent"
            notice = "Supervisor: Assigning product lookup to Search Agent."
        else:
            next_agent = "support_agent"
            notice = "Supervisor: Assigning question to Support Agent."

        return {
            "messages": [AIMessage(content=notice)],
            "next_agent": next_agent,
            "current_task": task,
        }

    return supervisor_agent


@step("research-agent", "agent")
async def research_worker(state: SupervisorState):
    topic, sort = parse_command(state["current_task"])
    try:
        result = await research_reply(topic, sort)
    except (ResearchError, ValueError) as exc:
        result = {"reply": str(exc), "papers": []}
    return {"active_agent": "research_agent", "next_agent": "supervisor", "task_complete": True,
            "messages": [AIMessage(content=result["reply"])], "final_reply": result["reply"],
            "papers": result["papers"]}


def make_search_worker(db: AsyncSession, llm: LLMService):
    """Worker #1: Delegates product search & stock checks to SearchNodes."""
    search_nodes = SearchNodes(db=db, llm=llm)

    @step("search-agent", "agent")
    async def search_worker_agent(state: SupervisorState) -> dict[str, Any]:
        task = state.get("current_task", "")
        sub_state: dict[str, Any] = {
            "organization_id": state["organization_id"],
            "user_id": state.get("user_id", ""),
            "thread_id": state.get("thread_id", ""),
            "user_query": task,
            "clarifications": {},
        }
        sub_state["parsed_query"] = state.get("last_search")
        sub_state.update(await search_nodes.parse_query_node(sub_state))

        if sub_state.get("clarifying_question"):
            reply = sub_state["clarifying_question"]
            return {
                "messages": [AIMessage(content=reply)],
                "active_agent": "search_agent",
                "matched_products": [],
                "final_reply": reply,
                "next_agent": "supervisor",
                "task_complete": True,
            }

        sub_state.update(await search_nodes.execute_search_node(sub_state))
        composed = await search_nodes.compose_answer_node(sub_state)
        reply = composed.get("final_reply", "")

        return {
            "messages": [AIMessage(content=reply)],
            "active_agent": "search_agent",
            "last_search": sub_state.get("parsed_query"),
            "matched_products": sub_state.get("matches", []),
            "final_reply": reply,
            "next_agent": "supervisor",
            "task_complete": True,
        }

    return search_worker_agent


def make_order_worker(db: AsyncSession, llm: LLMService):
    """Worker #2: Delegates order tracking, listing & cancellation to OrderNodes."""
    order_nodes = OrderNodes(db=db, llm=llm)

    @step("order-agent", "agent")
    async def order_worker_agent(state: SupervisorState) -> dict[str, Any]:
        task = state.get("current_task", "")
        sub_state: dict[str, Any] = {
            "organization_id": state["organization_id"],
            "user_id": state.get("user_id", ""),
            "thread_id": state.get("thread_id", ""),
            "user_query": task,
            "clarifications": {},
        }
        sub_state.update(await order_nodes.parse_query_node(sub_state))

        if sub_state.get("clarifying_question"):
            reply = sub_state["clarifying_question"]
            return {
                "messages": [AIMessage(content=reply)],
                "active_agent": "order_agent",
                "final_reply": reply,
                "next_agent": "supervisor",
                "task_complete": True,
            }

        parsed = sub_state.get("parsed_query") or {}
        if parsed.get("intent") == "cancel" and parsed.get("order_number") and not parsed.get("confirmed"):
            reply = (
                f"To cancel order {parsed['order_number']}, please confirm your cancellation request "
                "using the Order Tracking & Cancellation Agent or include 'confirm' in your message."
            )
            return {
                "messages": [AIMessage(content=reply)],
                "active_agent": "order_agent",
                "final_reply": reply,
                "next_agent": "supervisor",
                "task_complete": True,
            }

        sub_state.update(await order_nodes.execute_order_node(sub_state))
        composed = await order_nodes.compose_answer_node(sub_state)
        reply = composed.get("final_reply", "")

        return {
            "messages": [AIMessage(content=reply)],
            "active_agent": "order_agent",
            "order_data": sub_state.get("order"),
            "orders_list": sub_state.get("orders", []),
            "final_reply": reply,
            "next_agent": "supervisor",
            "task_complete": True,
        }

    return order_worker_agent


def make_returns_worker(db: AsyncSession, llm: LLMService, embedder=None):
    """Worker #3: Delegates return eligibility, policies & return creation to ReturnsNodes."""
    returns_nodes = ReturnsNodes(db=db, llm=llm, embedder=embedder)

    @step("returns-agent", "agent")
    async def returns_worker_agent(state: SupervisorState) -> dict[str, Any]:
        task = state.get("current_task", "")
        sub_state: dict[str, Any] = {
            "organization_id": state["organization_id"],
            "user_id": state.get("user_id", ""),
            "thread_id": state.get("thread_id", ""),
            "user_query": task,
            "clarifications": {},
        }
        sub_state.update(await returns_nodes.parse_query_node(sub_state))

        if sub_state.get("clarifying_question"):
            reply = sub_state["clarifying_question"]
            return {
                "messages": [AIMessage(content=reply)],
                "active_agent": "returns_agent",
                "final_reply": reply,
                "next_agent": "supervisor",
                "task_complete": True,
            }

        parsed = sub_state.get("parsed_query") or {}
        if parsed.get("intent") == "create_return" and parsed.get("order_number") and not parsed.get("confirmed"):
            reply = (
                f"Order {parsed['order_number']} is ready for return review. Please confirm submission "
                "using the Returns & Refund Policy Agent or include 'confirm' in your request."
            )
            return {
                "messages": [AIMessage(content=reply)],
                "active_agent": "returns_agent",
                "final_reply": reply,
                "next_agent": "supervisor",
                "task_complete": True,
            }

        sub_state.update(await returns_nodes.execute_return_node(sub_state))
        composed = await returns_nodes.compose_answer_node(sub_state)
        reply = composed.get("final_reply", "")

        return {
            "messages": [AIMessage(content=reply)],
            "active_agent": "returns_agent",
            "order_data": sub_state.get("order"),
            "return_record": sub_state.get("return_record"),
            "policy_summary": sub_state.get("policy_summary", {}),
            "final_reply": reply,
            "next_agent": "supervisor",
            "task_complete": True,
        }

    return returns_worker_agent


def make_support_worker(db: AsyncSession, llm: LLMService, embedder=None):
    """Worker #4: Retrieves approved support KB & drafts grounded answer."""
    support_nodes = SupportNodes(db=db, llm=llm, embedder=embedder)

    @step("support-agent", "agent")
    async def support_worker_agent(state: SupervisorState) -> dict[str, Any]:
        task = state.get("current_task", "")
        sub_state: dict[str, Any] = {
            "organization_id": state["organization_id"],
            "user_id": state.get("user_id", ""),
            "thread_id": state.get("thread_id", ""),
            "customer_message": task,
            "subject": task[:80],
            "clarifications": {},
        }
        sub_state.update(await support_nodes.retrieve_kb_node(sub_state))
        drafted = await support_nodes.draft_reply_node(sub_state)
        reply = drafted.get("draft_reply", "")

        return {
            "messages": [AIMessage(content=reply)],
            "active_agent": "support_agent",
            "citations": drafted.get("citations", []),
            "final_reply": reply,
            "next_agent": "supervisor",
            "task_complete": True,
        }

    return support_worker_agent


# ===================================
# Supervisor Router
# ===================================


def router(
    state: SupervisorState,
) -> Literal["supervisor", "search_agent", "order_agent", "returns_agent", "support_agent", "research_agent", "__end__"]:
    """Route to the next agent or END based on SupervisorState."""
    next_agent = state.get("next_agent", "supervisor")
    if next_agent == "end":
        return END
    if next_agent in ("supervisor", "search_agent", "order_agent", "returns_agent", "support_agent", "research_agent"):
        return next_agent
    return "supervisor"
