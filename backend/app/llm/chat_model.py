from typing import Any, Sequence

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from pydantic import Field

from app.config import get_settings
from app.llm.base import LLMConfigurationError


class MockToolChatModel(BaseChatModel):
    """
    Lightweight offline ChatModel supporting .bind_tools() for ReAct graphs,
    ToolNode loops, and Supervisor routing without paid keys.
    """

    model_name: str = "deterministic-mock"
    bound_tool_names: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "mock-tool-chat"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "MockToolChatModel":
        names = [getattr(t, "name", getattr(t, "__name__", str(t))) for t in tools]
        return self.model_copy(update={"bound_tool_names": names})

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        last_msg = messages[-1] if messages else HumanMessage(content="")
        text = str(getattr(last_msg, "content", ""))
        text_low = text.lower()
        all_text_low = " ".join(str(getattr(m, "content", "")) for m in messages).lower()

        # 1. Tool just finished -> return final natural-language answer (stops ReAct loop)
        if isinstance(last_msg, ToolMessage):
            reply = f"Here is what I found from the store inventory:\n{text}"
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])

        # 2. Supervisor routing prompt detection (Agents/multiaiagent.ipynb pattern)
        if "respond with only the agent name" in all_text_low or "deciding next agent" in all_text_low:
            from app.agents.order_agent.mock_handlers import mock_is_order_query
            from app.agents.returns_agent.mock_handlers import mock_is_return_query
            from app.agents.search_agent.mock_handlers import mock_is_product_search

            if mock_is_return_query(text_low):
                choice = "returns_agent"
            elif mock_is_order_query(text_low):
                choice = "order_agent"
            elif mock_is_product_search(text_low):
                choice = "search_agent"
            else:
                choice = "support_agent"
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=choice))])

        # 3. ReAct tool call selection (1-BasicChatbot / 2-HumanAssistance / 3-Debugging pattern)
        if self.bound_tool_names:
            first_human = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), last_msg)
            query = str(getattr(first_human, "content", "")).strip()
            query_low = query.lower()

            from app.agents.search_agent.mock_handlers import mock_parse_search_query

            parsed = mock_parse_search_query(query)
            has_item_clue = bool(parsed.product_type or parsed.brand or parsed.keywords)

            if "human_assistance" in self.bound_tool_names and (
                "assistance" in query_low or "expert" in query_low or not has_item_clue
            ):
                ai_msg = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "human_assistance",
                            "args": {
                                "query": "Could you share the product type, size, or color you want to check?"
                            },
                            "id": "call_human_1",
                            "type": "tool_call",
                        }
                    ],
                )
                return ChatResult(generations=[ChatGeneration(message=ai_msg)])

            for search_tool in ("search_catalog_tool", "search_products"):
                if search_tool in self.bound_tool_names and has_item_clue:
                    ai_msg = AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": search_tool,
                                "args": {"query": query},
                                "id": "call_search_1",
                                "type": "tool_call",
                            }
                        ],
                    )
                    return ChatResult(generations=[ChatGeneration(message=ai_msg)])

        # 4. Plain chat response fallback
        return ChatResult(
            generations=[
                ChatGeneration(
                    message=AIMessage(content=f"Mock response: received '{text[:120]}'.")
                )
            ]
        )


def create_chat_model(
    provider: str | None = None,
    model: str | None = None,
) -> BaseChatModel:
    """
    Create a LangChain BaseChatModel supporting .bind_tools() for our free-resource stack:
    - ollama (local http://localhost:11434/v1 or Ollama Cloud)
    - groq (fast free tier via OpenAI-compatible endpoint)
    - gemini (Google Gemini free tier)
    - mock (offline deterministic tool-calling model for tests)
    """
    settings = get_settings()
    selected = (provider or settings.LLM_PROVIDER).strip().lower()

    if selected == "mock":
        return MockToolChatModel(model_name=model or "deterministic-mock")

    if selected == "gemini":
        if not settings.GEMINI_API_KEY:
            raise LLMConfigurationError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini.")
        resolved = model or (
            settings.GEMINI_MODEL if settings.LLM_MODEL == "llama3.2" else settings.LLM_MODEL
        )
        return ChatGoogleGenerativeAI(
            model=resolved,
            google_api_key=settings.GEMINI_API_KEY,
            temperature=0,
        )

    if selected == "groq":
        if not settings.GROQ_API_KEY:
            raise LLMConfigurationError("GROQ_API_KEY is required when LLM_PROVIDER=groq.")
        resolved = model or (
            settings.GROQ_MODEL
            if settings.LLM_MODEL in ("llama3.2", "glm-5.3-flash:cloud")
            else settings.LLM_MODEL
        )
        return ChatOpenAI(
            model=resolved,
            api_key=settings.GROQ_API_KEY,
            base_url=settings.GROQ_BASE_URL,
            temperature=0,
        )

    if selected == "ollama":
        base_url = settings.OLLAMA_BASE_URL.strip().rstrip("/")
        resolved_key = settings.OLLAMA_API_KEY
        resolved_model = model or settings.LLM_MODEL
        if resolved_key and base_url == "http://localhost:11434":
            base_url = "https://ollama.com"
            if model is None and resolved_model == "llama3.2":
                resolved_model = "glm-5.3-flash:cloud"
        if base_url.endswith("/api"):
            base_url = base_url[:-4]
        return ChatOpenAI(
            model=resolved_model,
            api_key=resolved_key or "ollama",
            base_url=f"{base_url}/v1",
            temperature=0,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{selected}' for create_chat_model."
    )
