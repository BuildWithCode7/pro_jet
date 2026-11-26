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
    in_tok = usage_meta.get("input_tokens") or usage_meta.get("prompt_tokens")
    out_tok = usage_meta.get("output_tokens") or usage_meta.get("completion_tokens")
    return in_tok, out_tok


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
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise LLMConfigurationError(
                "langchain-google-genai is not installed. Install it or use LLM_PROVIDER=ollama."
            ) from exc

        self.client = ChatGoogleGenerativeAI(
            model=self.model,
            google_api_key=api_key,
            temperature=0,
        )

    async def generate_structured(self, prompt: str, schema: Type[T]) -> LLMResult[T]:
        try:
            structured_llm = self.client.with_structured_output(schema)
            result = await structured_llm.ainvoke(prompt)
            if isinstance(result, schema):
                return LLMResult(value=result)
            if isinstance(result, dict):
                return LLMResult(value=schema.model_validate(result))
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
            res = await self.client.ainvoke(prompt)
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
        result = await structured_llm.ainvoke(prompt)
        if isinstance(result, schema):
            return LLMResult(value=result)
        if isinstance(result, dict):
            return LLMResult(value=schema.model_validate(result))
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
        from app.agents.schemas import (
            Requirements, ProposalOutline, OutlineSection,
            DraftSection, Claim, ReviewResult
        )

        prompt_lower = prompt.lower()

        if schema == Requirements:
            client = "Acme Corp" if "acme" in prompt_lower else "Enterprise Partner"
            return Requirements(
                client_name=client,
                deadline="2026-12-31",
                mandatory_sections=[
                    "Executive Summary",
                    "Technical Architecture & Implementation",
                    "Security & Compliance",
                    "Pricing & Commercials",
                ],
                evaluation_criteria=["Technical rigor", "SLA compliance", "Cost efficiency"],
                required_deliverables=["Technical Proposal", "SOC 2 Type II Report", "Implementation Timeline"],
                compliance_requirements=["SOC 2 Type II", "GDPR", "ISO 27001"],
            )  # type: ignore

        if schema == ProposalOutline:
            sections = [
                OutlineSection(
                    title="Executive Summary",
                    purpose="Summarize company background, solution alignment, and value proposition.",
                    required_evidence=["company profile", "executive overview"],
                ),
                OutlineSection(
                    title="Technical Architecture & Implementation",
                    purpose="Detail system architecture, high availability, and operational SLAs.",
                    required_evidence=["product capabilities", "platform sla"],
                ),
                OutlineSection(
                    title="Security & Compliance",
                    purpose="Demonstrate compliance with enterprise security requirements.",
                    required_evidence=["security audit", "compliance certificates"],
                ),
                OutlineSection(
                    title="Pricing & Commercials",
                    purpose="Provide transparent licensing and service tier breakdown.",
                    required_evidence=["pricing policy"],
                ),
            ]

            user_inputs_text = ""
            if "user-provided inputs:" in prompt_lower:
                user_inputs_text = prompt_lower.split("user-provided inputs:")[1].split("\n")[0]
            elif "user-provided information:" in prompt_lower:
                user_inputs_text = prompt_lower.split("user-provided information:")[1].split("\n")[0]

            missing = []
            if "budget" not in user_inputs_text and "250,000" not in user_inputs_text:
                missing.append("Client target budget")
            if "start date" not in user_inputs_text and "2027" not in user_inputs_text and "timeline" not in user_inputs_text:
                missing.append("Target project start date")

            return ProposalOutline(sections=sections, missing_information=missing)  # type: ignore

        if schema == DraftSection:
            title = "Proposal Section"
            if "executive summary" in prompt_lower:
                title = "Executive Summary"
            elif "technical architecture" in prompt_lower:
                title = "Technical Architecture & Implementation"
            elif "security" in prompt_lower:
                title = "Security & Compliance"
            elif "pricing" in prompt_lower:
                title = "Pricing & Commercials"

            chunk_ids = re.findall(r"CHUNK_ID:\s*([a-f0-9\-]+)", prompt, re.IGNORECASE)
            claims = []
            if chunk_ids:
                claims.append(Claim(
                    claim_id=f"claim_{chunk_ids[0][:8]}",
                    text="The solution satisfies all operational criteria based on verified documentation.",
                    evidence_chunk_ids=[chunk_ids[0]],
                    provenance="company_knowledge",
                ))

            content = (
                f"This section details {title.lower()}. Nexora Technologies delivers an enterprise-grade "
                "document production platform engineered for high-availability enterprise environments. "
                "Our systems guarantee 99.9% uptime with full SOC 2 Type II compliance."
            )
            return DraftSection(title=title, content=content, claims=claims)  # type: ignore

        if schema == ReviewResult:
            unsupported = []
            if "force_unsupported" in prompt_lower or "fake_chunk" in prompt_lower:
                unsupported.append("claim_fake_001")
            passed = len(unsupported) == 0
            return ReviewResult(
                completeness_score=95 if passed else 70,
                issues=[] if passed else ["Unsupported factual claims identified."],
                unsupported_claim_ids=unsupported,
                missing_sections=[],
                consistency_issues=[],
                passed=passed,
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
            result = await self.adapter.generate_structured(prompt, schema)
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
                fb_result = await fallback.generate_structured(prompt, schema)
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
            result = await self.adapter.generate_text(prompt)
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
                fb_result = await fallback.generate_text(prompt)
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
