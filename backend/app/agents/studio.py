"""
LangGraph Studio entry point (follows Agentic-LanggraphCrash-course/3-Debugging/agent.py).
Run locally with: langgraph dev (from backend/)
"""

import os
from langgraph.checkpoint.memory import MemorySaver

from app.agents.search_agent.search_graph import make_search_tool_graph
from app.agents.search_agent.tools import human_assistance, search_products
from app.llm.base import LLMConfigurationError
from app.llm.chat_model import create_chat_model


def make_studio_search_agent():
    """Compile the ReAct Search Tool Agent for LangGraph Studio debugging."""
    provider = os.getenv("STUDIO_LLM_PROVIDER")
    try:
        chat_model = create_chat_model(provider=provider)
    except LLMConfigurationError:
        chat_model = create_chat_model(provider="mock")

    tools = [search_products, human_assistance]
    return make_search_tool_graph(
        chat_model=chat_model,
        tools=tools,
        checkpointer=MemorySaver(),
    )


search_tool_agent = make_studio_search_agent()
