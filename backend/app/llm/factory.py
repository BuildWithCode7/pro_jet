from app.config import get_settings
from app.llm.base import (
    BaseLLMProvider,
    GeminiFreeLLMProvider,
    LLMConfigurationError,
    MockLLMProvider,
    OllamaLLMProvider,
    OpenAIOptionalProvider,
)


def create_llm_provider(
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> BaseLLMProvider:
    """
    Factory that constructs the configured LLM provider.
    Defaults to local Ollama; never silently selects or falls back to paid APIs.
    """
    settings = get_settings()
    selected = (provider or settings.LLM_PROVIDER).strip().lower()

    if selected == "ollama":
        return OllamaLLMProvider(
            model=model or settings.LLM_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            timeout=settings.OLLAMA_TIMEOUT_SECONDS,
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
