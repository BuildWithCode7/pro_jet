import asyncio
import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, Type, TypeVar

import httpx
from pydantic import BaseModel

from app.config import get_settings
from app.services.observability import observability
from app.services.tracing import generate

T = TypeVar("T", bound=BaseModel)


class LLMProviderError(RuntimeError):
    """Raised when an LLM provider fails or is misconfigured."""


class LLMConfigurationError(LLMProviderError):
    """Raised when required provider credentials or configuration are missing."""


class LLMQuotaExceededError(LLMProviderError):
    """Raised when a free hosted provider's quota or rate limit is exhausted."""


@dataclass
class LLMResult(Generic[T]):
    value: T
    input_tokens: int | None = None
    output_tokens: int | None = None


def _strip_json_fences(raw: str) -> str:
    """Strip markdown ```json fences if returned by an open-weight model."""
    cleaned = raw.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def _extract_token_counts(usage_meta: Any) -> tuple[int | None, int | None]:
    if not isinstance(usage_meta, dict):
        return None, None
    in_tok = usage_meta.get("input_tokens", usage_meta.get("prompt_tokens"))
    out_tok = usage_meta.get("output_tokens", usage_meta.get("completion_tokens"))
    return in_tok, out_tok


async def _structured_with_usage(chain, prompt):
    # A usage-only callback avoids exporting prompts, model responses or graph state.
    from langchain_core.callbacks import UsageMetadataCallbackHandler
    handler = UsageMetadataCallbackHandler()
    result = await chain.ainvoke(prompt, config={"callbacks": [handler]})
    counts = {}
    for key in ("input_tokens", "output_tokens"):
        values = [usage[key] for usage in handler.usage_metadata.values() if key in usage]
        if values:
            counts[key] = sum(values)
    return result, counts


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "429",
            "quota",
            "resourceexhausted",
            "resource_exhausted",
            "rate limit",
            "rate_limit",
            "too many requests",
        )
    )


class BaseLLMProvider(ABC):
    provider_name: str

    def __init__(self, model: str):
        self.model = model

    @abstractmethod
    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        ...

    @abstractmethod
    async def generate_text(self, prompt: str) -> LLMResult[str]:
        ...


class OllamaLLMProvider(BaseLLMProvider):
    """Ollama LLM provider communicating over HTTP (local keyless or authenticated cloud/remote)."""
    provider_name = "ollama"

    def __init__(
        self,
        model: str,
        base_url: str,
        timeout: float = 120.0,
        api_key: str | None = None,
    ):
        super().__init__(model=model)
        cleaned_url = base_url.strip().rstrip("/")
        if cleaned_url.endswith("/api"):
            cleaned_url = cleaned_url[:-4]
        self.base_url = cleaned_url
        self.timeout = timeout
        self.api_key = api_key if api_key and not api_key.startswith("your_") else None

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/api/chat"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.ConnectError as exc:
            raise LLMProviderError(
                f"Ollama is not reachable at {self.base_url}. "
                f"Start Ollama locally (e.g. 'ollama serve' and 'ollama pull {self.model}'), "
                "or switch LLM_PROVIDER=gemini / LLM_PROVIDER=mock."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Ollama request timed out after {self.timeout}s for model '{self.model}'."
            ) from exc

        if response.status_code in (401, 403):
            raise LLMConfigurationError(
                f"Ollama authentication failed ({response.status_code}) at {self.base_url}. "
                "Verify OLLAMA_API_KEY in backend/.env."
            )
        if response.status_code == 402:
            raise LLMQuotaExceededError(
                f"Ollama Cloud at {self.base_url} requires paid usage credits or a subscription "
                f"(HTTP 402 for model '{self.model}'): {response.text[:250]}"
            )
        if response.status_code == 429:
            raise LLMQuotaExceededError(
                f"Ollama rate limit or quota exceeded (429) for model '{self.model}'."
            )
        if response.status_code == 404:
            if "ollama.com" in self.base_url:
                raise LLMProviderError(
                    f"Ollama Cloud model '{self.model}' not found at {self.base_url}. "
                    "Set LLM_MODEL to a valid Ollama Cloud model (e.g. 'glm-5.3-flash:cloud', 'gemma4:31b', 'gpt-oss:20b')."
                )
            raise LLMProviderError(
                f"Ollama model '{self.model}' not found at {self.base_url}. "
                f"Pull it first with: ollama pull {self.model}"
            )
        if response.status_code >= 400:
            raise LLMProviderError(
                f"Ollama returned HTTP {response.status_code}: {response.text[:300]}"
            )
        return response.json()

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        json_schema = schema.model_json_schema()
        system_msg = (
            "You are a precise structured extraction and drafting assistant. "
            "Respond ONLY with valid JSON conforming to this schema:\n"
            f"{json.dumps(json_schema)}"
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0},
            "format": json_schema,
        }
        try:
            data = await self._post_chat(payload)
        except LLMProviderError as exc:
            # Compatibility fallback for older Ollama versions supporting format="json" only
            if "400" in str(exc):
                payload["format"] = "json"
                data = await self._post_chat(payload)
            else:
                raise

        content = data.get("message", {}).get("content", "")
        cleaned = _strip_json_fences(content)
        try:
            parsed = schema.model_validate_json(cleaned)
        except Exception as exc:
            raise LLMProviderError(
                f"Ollama model '{self.model}' returned invalid JSON for {schema.__name__}: {exc}"
            ) from exc

        return LLMResult(
            value=parsed,
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )

    async def generate_text(self, prompt: str) -> LLMResult[str]:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": 0},
        }
        data = await self._post_chat(payload)
        content = data.get("message", {}).get("content", "")
        return LLMResult(
            value=str(content),
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )


class GroqLLMProvider(BaseLLMProvider):
    """Groq hosted LLM provider using OpenAI-compatible REST API with JSON mode."""
    provider_name = "groq"

    def __init__(
        self,
        model: str,
        api_key: str | None,
        base_url: str = "https://api.groq.com/openai/v1",
        timeout: float = 60.0,
    ):
        super().__init__(model=model)
        if not api_key or api_key.startswith("your_"):
            raise LLMConfigurationError(
                "GROQ_API_KEY is required when LLM_PROVIDER=groq. "
                "Add GROQ_API_KEY in backend/.env (https://console.groq.com/keys)."
            )
        self.api_key = api_key
        self.base_url = base_url.strip().rstrip("/")
        self.timeout = timeout

    async def _post_completions(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.ConnectError as exc:
            raise LLMProviderError(f"Could not connect to Groq API at {self.base_url}.") from exc
        except httpx.TimeoutException as exc:
            raise LLMProviderError(f"Groq request timed out after {self.timeout}s.") from exc

        if response.status_code in (401, 403):
            raise LLMConfigurationError(
                f"Groq authentication failed ({response.status_code}). Verify GROQ_API_KEY in backend/.env."
            )
        if response.status_code == 429:
            raise LLMQuotaExceededError(
                f"Groq rate limit or quota exceeded (429) for model '{self.model}'."
            )
        if response.status_code >= 400:
            raise LLMProviderError(
                f"Groq returned HTTP {response.status_code}: {response.text[:300]}"
            )
        return response.json()

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        json_schema = schema.model_json_schema()
        system_msg = (
            "You are a precise structured extraction and support assistant. "
            "Respond ONLY with a valid JSON object matching this JSON Schema (no markdown, no extra text):\n"
            f"{json.dumps(json_schema)}"
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        data = await self._post_completions(payload)
        choices = data.get("choices") or []
        content = choices[0].get("message", {}).get("content", "") if choices else ""
        cleaned = _strip_json_fences(content)
        try:
            parsed = schema.model_validate_json(cleaned)
        except Exception as exc:
            raise LLMProviderError(
                f"Groq model '{self.model}' returned invalid JSON for {schema.__name__}: {exc}"
            ) from exc

        in_tok, out_tok = _extract_token_counts(data.get("usage"))
        return LLMResult(value=parsed, input_tokens=in_tok, output_tokens=out_tok)

    async def generate_text(self, prompt: str) -> LLMResult[str]:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }
        data = await self._post_completions(payload)
        choices = data.get("choices") or []
        content = choices[0].get("message", {}).get("content", "") if choices else ""
        in_tok, out_tok = _extract_token_counts(data.get("usage"))
        return LLMResult(value=str(content), input_tokens=in_tok, output_tokens=out_tok)


class GeminiFreeLLMProvider(BaseLLMProvider):
    """Free-tier Gemini API provider using langchain-google-genai."""
    provider_name = "gemini"

    def __init__(self, model: str, api_key: str | None):
        super().__init__(model=model)
        if not api_key or api_key.startswith("your_"):
            raise LLMConfigurationError(
                "GEMINI_API_KEY is required when LLM_PROVIDER=gemini. "
                "Set GEMINI_API_KEY or switch to local Ollama (LLM_PROVIDER=ollama)."
            )
        self._api_key = api_key
        self._client = None
        self._init_lock = asyncio.Lock()

    async def _get_client(self):
        # Local chat routes never need to load the SDK or open an HTTP transport.
        async with self._init_lock:
            if self._client is None:
                self._client = await asyncio.to_thread(self._build_client)
            return self._client

    def _build_client(self):
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise LLMConfigurationError(
                "langchain-google-genai is not installed. Install it or use LLM_PROVIDER=ollama."
            ) from exc

        return ChatGoogleGenerativeAI(
            model=self.model,
            google_api_key=self._api_key,
        )

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        try:
            client = await self._get_client()
            structured_llm = client.with_structured_output(schema)
            result, counts = await _structured_with_usage(structured_llm, prompt)
            if isinstance(result, schema):
                return LLMResult(value=result, **counts)
            if isinstance(result, dict):
                return LLMResult(value=schema.model_validate(result), **counts)
            raise LLMProviderError(f"Unexpected Gemini structured response type: {type(result)}")
        except Exception as exc:
            if _is_quota_error(exc):
                raise LLMQuotaExceededError(
                    f"Gemini free-tier quota or rate limit exhausted for model '{self.model}'. "
                    "Wait for quota reset, set LLM_QUOTA_FALLBACK_PROVIDER=ollama, "
                    "or switch LLM_PROVIDER=ollama."
                ) from exc
            raise LLMProviderError(f"Gemini structured call failed: {exc}") from exc

    async def generate_text(self, prompt: str) -> LLMResult[str]:
        try:
            client = await self._get_client()
            res = await client.ainvoke(prompt)
            in_tok, out_tok = _extract_token_counts(getattr(res, "usage_metadata", None))
            return LLMResult(value=str(res.content), input_tokens=in_tok, output_tokens=out_tok)
        except Exception as exc:
            if _is_quota_error(exc):
                raise LLMQuotaExceededError(
                    f"Gemini free-tier quota or rate limit exhausted for model '{self.model}'."
                ) from exc
            raise LLMProviderError(f"Gemini text call failed: {exc}") from exc


class OpenAIOptionalProvider(BaseLLMProvider):
    """Optional paid OpenAI provider (never selected by default)."""
    provider_name = "openai"

    def __init__(self, model: str, api_key: str | None):
        super().__init__(model=model)
        if not api_key or api_key in ("mock-key", "") or api_key.startswith("your_"):
            raise LLMConfigurationError(
                "OPENAI_API_KEY is required when LLM_PROVIDER=openai."
            )
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise LLMConfigurationError(
                "Optional package 'langchain-openai' is not installed. "
                "Install it explicitly or use a free provider (LLM_PROVIDER=ollama)."
            ) from exc

        self.client = ChatOpenAI(model=self.model, api_key=api_key, temperature=0)

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        structured_llm = self.client.with_structured_output(schema)
        result, counts = await _structured_with_usage(structured_llm, prompt)
        if isinstance(result, schema):
            return LLMResult(value=result, **counts)
        if isinstance(result, dict):
            return LLMResult(value=schema.model_validate(result), **counts)
        raise LLMProviderError(f"Unexpected OpenAI structured output: {type(result)}")

    async def generate_text(self, prompt: str) -> LLMResult[str]:
        res = await self.client.ainvoke(prompt)
        in_tok, out_tok = _extract_token_counts(getattr(res, "usage_metadata", None))
        return LLMResult(value=str(res.content), input_tokens=in_tok, output_tokens=out_tok)


class MockLLMProvider(BaseLLMProvider):
    """Deterministic zero-cost offline provider for unit tests and offline verification."""
    provider_name = "mock"

    def __init__(self, model: str = "deterministic-mock"):
        super().__init__(model=model)

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        return LLMResult(value=self._mock_structured_output(prompt, schema))

    async def generate_text(self, prompt: str) -> LLMResult[str]:
        return LLMResult(value=f"Generated text response based on provided input:\n{prompt[:200]}...")

    @staticmethod
    def _mock_structured_output(prompt: str, schema: Type[T]) -> T:
        prompt_lower = prompt.lower()

        from app.agents.order_agent.mock_handlers import (
            mock_compose_order_answer,
            mock_is_order_query,
            mock_parse_order_query,
        )
        from app.agents.order_agent.schemas import OrderAgentAnswer, OrderQuery
        from app.agents.returns_agent.mock_handlers import (
            mock_compose_return_answer,
            mock_is_return_query,
            mock_parse_return_query,
        )
        from app.agents.returns_agent.schemas import ReturnAgentAnswer, ReturnQuery
        from app.agents.search_agent.mock_handlers import (
            mock_compose_search_answer,
            mock_is_product_search,
            mock_parse_search_query,
        )
        from app.agents.search_agent.search_schemas import (
            ProductSearchQuery,
            SearchAgentAnswer,
        )
        from app.agents.support_schemas import (
            Claim,
            TicketTriage,
            SupportDraft,
            SupportReviewResult,
        )

        if schema == ProductSearchQuery:
            return mock_parse_search_query(prompt)  # type: ignore

        if schema == SearchAgentAnswer:
            return mock_compose_search_answer(prompt)  # type: ignore

        if schema == OrderQuery:
            return mock_parse_order_query(prompt)  # type: ignore

        if schema == OrderAgentAnswer:
            return mock_compose_order_answer(prompt)  # type: ignore

        if schema == ReturnQuery:
            return mock_parse_return_query(prompt)  # type: ignore

        if schema == ReturnAgentAnswer:
            return mock_compose_return_answer(prompt)  # type: ignore

        if schema == TicketTriage:
            msg_section = prompt_lower.split("customer message:")[-1] if "customer message:" in prompt_lower else prompt_lower
            clarified = "customer clarifications:" in prompt_lower and "{}" not in prompt_lower.split("customer clarifications:")[-1].split("\n")[0]

            category = "general"
            priority = "medium"
            sentiment = "neutral"
            is_product_search = False
            is_order_request = False
            is_return_request = False
            escalation = False
            reason = None
            needs_clarification = False
            questions = []

            if any(w in msg_section for w in ("billing", "invoice", "charge", "charged twice", "double charge")):
                category = "billing"
                priority = "high"
                escalation = True
                reason = "Billing/refund policies require human support agent authorization."
            elif any(w in msg_section for w in ("breach", "hacked", "unauthorized")):
                category = "security"
                priority = "urgent"
                sentiment = "frustrated"
                escalation = True
                reason = "Urgent security incident escalation."
            elif mock_is_return_query(msg_section):
                category = "returns_refund"
                priority = "low"
                is_return_request = True
            elif mock_is_order_query(msg_section):
                category = "order_tracking"
                priority = "low"
                is_order_request = True
            elif any(w in msg_section for w in ("refund", "cancel")):
                category = "billing"
                priority = "high"
                escalation = True
                reason = "Billing/refund policies require human support agent authorization."
            elif any(w in msg_section for w in ("soc 2", "sla", "uptime", "encryption", "password", "sso", "api")):
                category = "technical"
            elif any(w in msg_section for w in ("human", "agent", "representative", "speak to someone")):
                escalation = True
                reason = "Customer explicitly requested a human support specialist."
            elif mock_is_product_search(msg_section):
                category = "product_search"
                priority = "low"
                is_product_search = True

            if any(w in msg_section for w in ("frustrated", "angry", "unacceptable", "broken")):
                sentiment = "frustrated"

            if not (is_product_search or is_order_request or is_return_request) and not clarified and any(w in msg_section for w in ("not working", "error", "broken", "issue")) and len(msg_section.strip()) < 80:
                needs_clarification = True
                questions = ["Which feature or endpoint are you experiencing this issue with?", "What error code or message is displayed?"]

            return TicketTriage(
                category=category,
                priority=priority,
                sentiment=sentiment,
                summary=msg_section.strip()[:120],
                is_product_search=is_product_search,
                is_order_request=is_order_request,
                is_return_request=is_return_request,
                needs_clarification=needs_clarification,
                clarifying_questions=questions,
                escalation_required=escalation,
                escalation_reason=reason,
            )  # type: ignore

        if schema == SupportDraft:
            chunk_ids = re.findall(r"CHUNK_ID:\s*([a-f0-9\-]+)", prompt, re.IGNORECASE)
            customer_part = (
                prompt_lower.split("customer message:")[-1].split("approved support knowledge base:")[0]
                if "customer message:" in prompt_lower
                else prompt_lower
            )
            needs_human = "escalation_required: true" in prompt_lower or any(
                w in customer_part for w in ("refund", "billing", "breach", "speak to someone")
            )
            claims = []
            if chunk_ids:
                claims.append(Claim(
                    claim_id=f"claim_{chunk_ids[0][:8]}",
                    text="Response is grounded directly in approved customer support documentation.",
                    evidence_chunk_ids=[chunk_ids[0]],
                    provenance="company_knowledge",
                ))
                confidence = 92
                reply_text = (
                    "Thank you for contacting support. Based on our verified documentation, "
                    "our platform provides 99.9% monthly uptime SLA, AES-256 encryption at rest, "
                    "and full SOC 2 Type II compliance. Let us know if you need any further assistance!"
                )
            else:
                confidence = 40
                needs_human = True
                reply_text = (
                    "Thank you for reaching out. I could not find an approved knowledge article covering "
                    "your exact request, so I am escalating this ticket to a human support specialist."
                )

            return SupportDraft(
                reply_text=reply_text,
                claims=claims,
                confidence_score=confidence,
                suggested_actions=["Review KB reference" if chunk_ids else "Assign to specialist"],
                needs_human_agent=needs_human,
                escalation_reason="Requires specialist sign-off" if needs_human else None,
            )  # type: ignore

        if schema == SupportReviewResult:
            return SupportReviewResult(
                passed=True,
                policy_compliant=True,
                completeness_score=95,
                issues=[],
                unsupported_claim_ids=[],
                requires_human_approval=False,
            )  # type: ignore

        return schema()


class LLMService:
    """
    Provider-independent LLM service facade.
    Defaults to local Ollama via settings (never calls paid APIs by default,
    and never silently falls back to a paid provider).
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        provider: str | None = None,
        quota_fallback_provider: str | None = None,
    ):
        from app.llm.factory import create_llm_provider

        settings = get_settings()
        # Preserve explicit mock trigger used by offline unit tests
        if api_key == "mock-key" and provider is None:
            provider = "mock"

        self.provider_name = (provider or settings.LLM_PROVIDER).lower()
        self.quota_fallback_provider = (
            quota_fallback_provider
            if quota_fallback_provider is not None
            else settings.LLM_QUOTA_FALLBACK_PROVIDER
        )
        self.adapter = create_llm_provider(
            provider=self.provider_name,
            model=model,
            api_key=api_key,
        )
        self.model = self.adapter.model

    async def generate_structured(self, prompt: str, schema: Type[T]) -> T:
        start = time.perf_counter()
        op = f"structured:{schema.__name__}"
        try:
            result = await generate(self.adapter, op, prompt, schema)
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            )
            return result.value
        except LLMQuotaExceededError as exc:
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                status="quota_exhausted",
                error=str(exc),
            )
            if self.quota_fallback_provider and self.quota_fallback_provider.lower() == "ollama":
                from app.llm.factory import create_llm_provider
                fallback = create_llm_provider(provider="ollama")
                fb_start = time.perf_counter()
                fb_result = await generate(fallback, f"{op}:fallback", prompt, schema)
                observability.log_llm_call(
                    provider=fallback.provider_name,
                    model=fallback.model,
                    operation=f"{op}:fallback",
                    duration_ms=(time.perf_counter() - fb_start) * 1000,
                    input_tokens=fb_result.input_tokens,
                    output_tokens=fb_result.output_tokens,
                )
                return fb_result.value
            raise
        except Exception as exc:
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                status="error",
                error=str(exc),
            )
            raise

    async def generate_text(self, prompt: str) -> str:
        start = time.perf_counter()
        op = "text"
        try:
            result = await generate(self.adapter, op, prompt)
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
            )
            return result.value
        except LLMQuotaExceededError as exc:
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                status="quota_exhausted",
                error=str(exc),
            )
            if self.quota_fallback_provider and self.quota_fallback_provider.lower() == "ollama":
                from app.llm.factory import create_llm_provider
                fallback = create_llm_provider(provider="ollama")
                fb_result = await generate(fallback, f"{op}:fallback", prompt)
                return fb_result.value
            raise
        except Exception as exc:
            observability.log_llm_call(
                provider=self.adapter.provider_name,
                model=self.adapter.model,
                operation=op,
                duration_ms=(time.perf_counter() - start) * 1000,
                status="error",
                error=str(exc),
            )
            raise
