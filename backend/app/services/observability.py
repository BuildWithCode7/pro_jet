import logging
import time
from typing import Any
from app.config import get_settings

settings = get_settings()

logger = logging.getLogger("docops")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))


class ObservabilityService:
    """
    Application observability using standard structured Python logging and
    optional self-hosted Langfuse tracing (disabled by default).
    Never logs API keys, passwords, or raw sensitive document bodies.
    """

    def __init__(self):
        self.langfuse = None
        if (
            settings.LANGFUSE_ENABLED
            and settings.LANGFUSE_PUBLIC_KEY
            and settings.LANGFUSE_SECRET_KEY
        ):
            try:
                from langfuse import Langfuse
                self.langfuse = Langfuse(
                    public_key=settings.LANGFUSE_PUBLIC_KEY,
                    secret_key=settings.LANGFUSE_SECRET_KEY,
                    host=settings.LANGFUSE_HOST,
                )
                logger.info(
                    "Self-hosted Langfuse tracing initialized host=%s",
                    settings.LANGFUSE_HOST,
                )
            except ImportError:
                logger.warning(
                    "LANGFUSE_ENABLED=true but 'langfuse' package is not installed. "
                    "Continuing with standard structured logging."
                )
            except Exception as exc:
                logger.warning("Failed to initialize self-hosted Langfuse: %s", exc)

    def log_workflow_step(
        self,
        step: str,
        document_id: str | None = None,
        thread_id: str | None = None,
        status: str = "ok",
        duration_ms: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        safe_meta = self._sanitize_metadata(metadata or {})
        logger.info(
            "workflow_step step=%s status=%s document_id=%s thread_id=%s duration_ms=%s meta=%s",
            step,
            status,
            document_id,
            thread_id,
            f"{duration_ms:.1f}" if duration_ms is not None else "n/a",
            safe_meta,
        )

    def log_llm_call(
        self,
        provider: str,
        model: str,
        operation: str,
        duration_ms: float,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        status: str = "success",
        error: str | None = None,
    ) -> None:
        if status == "success":
            logger.info(
                "llm_call provider=%s model=%s op=%s duration_ms=%.1f in_tokens=%s out_tokens=%s",
                provider,
                model,
                operation,
                duration_ms,
                input_tokens if input_tokens is not None else "n/a",
                output_tokens if output_tokens is not None else "n/a",
            )
        else:
            logger.error(
                "llm_call_error provider=%s model=%s op=%s duration_ms=%.1f error=%s",
                provider,
                model,
                operation,
                duration_ms,
                error,
            )

        if self.langfuse is not None:
            try:
                trace = self.langfuse.trace(name=f"llm:{operation}")
                trace.generation(
                    name=operation,
                    model=f"{provider}/{model}",
                    usage={
                        "input": input_tokens or 0,
                        "output": output_tokens or 0,
                    },
                    metadata={"duration_ms": round(duration_ms, 2), "status": status},
                )
            except Exception:
                # Never break workflow on observability export failure
                pass

    @staticmethod
    def _sanitize_metadata(data: dict[str, Any]) -> dict[str, Any]:
        sensitive_keys = {"api_key", "password", "secret", "token", "source_text", "content", "file_bytes"}
        sanitized = {}
        for k, v in data.items():
            if any(sk in k.lower() for sk in sensitive_keys):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = v
        return sanitized


observability = ObservabilityService()
