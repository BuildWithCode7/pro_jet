from app.config import get_settings
from app.llm.base import (
    BaseLLMProvider,
    GeminiFreeLLMProvider,
    GroqLLMProvider,
    LLMConfigurationError,
    MockLLMProvider,
    OllamaLLMProvider,
    OpenAIOptionalProvider,
)
from app.llm.chat_model import create_chat_model

__all__ = ["create_llm_provider", "create_chat_model"]


def create_llm_provider(
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> BaseLLMProvider:
    """
    Factory that constructs the configured LLM provider.
    Supports free-tier Groq, local/cloud Ollama, Gemini free tier, offline mock, and optional OpenAI.
    Never silently selects or falls back to paid APIs.
    """
    settings = get_settings()
    selected = (provider or settings.LLM_PROVIDER).strip().lower()

    if selected == "groq":
        resolved_model = model or (
            settings.GROQ_MODEL
            if settings.LLM_MODEL in ("llama3.2", "glm-5.3-flash:cloud")
            else settings.LLM_MODEL
        )
        return GroqLLMProvider(
            model=resolved_model,
            api_key=api_key or settings.GROQ_API_KEY,
            base_url=settings.GROQ_BASE_URL,
            timeout=settings.GROQ_TIMEOUT_SECONDS,
        )

    if selected == "ollama":
        resolved_api_key = api_key or settings.OLLAMA_API_KEY
        resolved_base_url = settings.OLLAMA_BASE_URL
        resolved_model = model or settings.LLM_MODEL
        # If an OLLAMA_API_KEY is supplied while base URL is still local default, route to Ollama Cloud
        if resolved_api_key and resolved_base_url.rstrip("/") == "http://localhost:11434":
            resolved_base_url = "https://ollama.com"
            if model is None and resolved_model == "llama3.2":
                resolved_model = "glm-5.3-flash:cloud"
        return OllamaLLMProvider(
            model=resolved_model,
            base_url=resolved_base_url,
            timeout=settings.OLLAMA_TIMEOUT_SECONDS,
            api_key=resolved_api_key,
        )

    if selected == "gemini":
        resolved_model = model or (
            settings.GEMINI_MODEL
            if settings.LLM_MODEL == "llama3.2"
            else settings.LLM_MODEL
        )
        return GeminiFreeLLMProvider(
            model=resolved_model,
            api_key=api_key or settings.GEMINI_API_KEY,
        )

    if selected == "mock":
        return MockLLMProvider(model=model or "deterministic-mock")

    if selected == "openai":
        return OpenAIOptionalProvider(
            model=model or settings.OPENAI_MODEL or "gpt-4o-mini",
            api_key=api_key or settings.OPENAI_API_KEY,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{selected}'. "
        "Supported free providers: 'ollama', 'gemini', 'mock' (or optional 'openai')."
    )
