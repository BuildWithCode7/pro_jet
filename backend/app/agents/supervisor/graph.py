from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.supervisor.nodes import (
    research_worker,
    make_order_worker,
    make_returns_worker,
    make_search_worker,
    make_supervisor_agent,
    make_support_worker,
    router,
)
from app.agents.supervisor.state import SupervisorState
from app.llm.base import LLMService


def build_supervisor_graph(
    chat_model: BaseChatModel,
    db: AsyncSession,
    llm: LLMService,
    embedder=None,
    checkpointer=None,
):
    """
    Build the Multi-Agent Supervisor workflow (following multiaiagent.ipynb):
    START -> supervisor -> (search_agent | order_agent | returns_agent | support_agent | research_agent) -> supervisor -> END
    """
    workflow = StateGraph(SupervisorState)

    workflow.add_node("supervisor", make_supervisor_agent(chat_model))
    workflow.add_node("search_agent", make_search_worker(db=db, llm=llm))
    workflow.add_node("order_agent", make_order_worker(db=db, llm=llm))
    workflow.add_node("returns_agent", make_returns_worker(db=db, llm=llm, embedder=embedder))
    workflow.add_node("support_agent", make_support_worker(db=db, llm=llm, embedder=embedder))

    workflow.add_node("research_agent", research_worker)
    workflow.set_entry_point("supervisor")

    for node in ("supervisor", "search_agent", "order_agent", "returns_agent", "support_agent", "research_agent"):
        workflow.add_conditional_edges(
            node,
            router,
            {
                "supervisor": "supervisor",
                "search_agent": "search_agent",
                "order_agent": "order_agent",
                "returns_agent": "returns_agent",
                "research_agent": "research_agent",
                "support_agent": "support_agent",
                END: END,
            },
        )

    return workflow.compile(checkpointer=checkpointer or MemorySaver())
