"""Opt-in Langfuse tracing. Only allowlisted summaries cross the SDK boundary."""
import asyncio
import hashlib
import hmac
import logging
from contextlib import ExitStack, contextmanager
from functools import wraps

logger = logging.getLogger(__name__)
_client = None
_key = None


def initialize(settings):
    global _client, _key
    if not settings.LANGFUSE_ENABLED or _client is not None:
        return
    if not settings.LANGFUSE_PUBLIC_KEY or not settings.LANGFUSE_SECRET_KEY:
        logger.warning("Langfuse disabled because project keys are missing")
        return
    try:
        from langfuse import Langfuse, is_langfuse_span
        _client = Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            base_url=settings.LANGFUSE_BASE_URL or settings.LANGFUSE_HOST,
            environment=settings.APP_ENV.lower(),
            release=settings.LANGFUSE_RELEASE,
            sample_rate=settings.LANGFUSE_SAMPLE_RATE,
            should_export_span=is_langfuse_span,
        )
        _key = settings.LANGFUSE_SECRET_KEY.encode()
    except Exception:
        logger.warning("Could not initialize Langfuse. Continuing without tracing")


async def shutdown():
    global _client, _key
    client, _client, _key = _client, None, None
    if client is not None:
        try:
            await asyncio.to_thread(client.flush)
        except Exception:
            logger.warning("Langfuse flush failed")


def _identifier(kind, *values):
    value = ":".join([kind, *map(str, values)])
    return hmac.new(_key, value.encode(), hashlib.sha256).hexdigest()[:32]


def update(span, **fields):
    if span is not None:
        try:
            span.update(**fields)
        except Exception:
            logger.warning("Langfuse observation update failed")


@contextmanager
def observation(name, kind="span", *, user=None, session=None, **fields):
    """Keep exporter errors isolated. Never let OTel record raw application exceptions."""
    if _client is None:
        yield None
        return
    stack = ExitStack()
    span = None
    try:
        try:
            if user is not None:
                from langfuse import propagate_attributes
                tenant = user.organization_id
                stack.enter_context(propagate_attributes(
                    trace_name=name, user_id=_identifier("user", tenant, user.id),
                    session_id=_identifier("session", tenant, session) if session else None,
                    metadata={"tenant": _identifier("tenant", tenant), "feature": name},
                    tags=["shopsphere"],
                ))
            span = stack.enter_context(_client.start_as_current_observation(
                name=name, as_type=kind, **fields
            ))
        except Exception:
            logger.warning("Could not start Langfuse observation")
        try:
            yield span
        except Exception as exc:
            update(span, level="ERROR", status_message=type(exc).__name__)
            raise
    finally:
        try:
            stack.close()
        except Exception:
            logger.warning("Could not close Langfuse observation")


def summary(result):
    if isinstance(result, list):
        return {"count": len(result)}
    if not isinstance(result, dict):
        return {"completed": True}
    output = {}
    if "__interrupt__" in result:
        output["interrupted"] = bool(result["__interrupt__"])
    if "clarifying_question" in result:
        output["needs_clarification"] = bool(result["clarifying_question"])
    for key in ("exact_count", "partial_count", "out_of_stock_count", "total_catalog_checked"):
        if isinstance(result.get(key), int):
            output[key] = result[key]
    for key in ("matches", "matched_products", "papers", "citations", "orders_list", "chunks"):
        if isinstance(result.get(key), list):
            output[key] = len(result[key])
    for key in ("final_reply", "reply", "answer", "draft_reply"):
        if isinstance(result.get(key), str):
            output["reply_chars"] = len(result[key])
            break
    if result.get("active_agent") in ("search_agent", "order_agent", "returns_agent",
                                      "support_agent", "research_agent"):
        output["agent"] = result["active_agent"]
    return output or {"completed": True}


def step(name, kind="span"):
    def decorate(fn):
        @wraps(fn)
        async def wrapped(*args, **kwargs):
            if _client is None:
                return await fn(*args, **kwargs)
            fields = {}
            state = kwargs.get("state", args[-1] if args else None)
            if isinstance(state, dict):
                inputs = {}
                for key in ("current_task", "user_query", "customer_message"):
                    if isinstance(state.get(key), str):
                        inputs["message_chars"] = len(state[key])
                        break
                if isinstance(state.get("matches"), list):
                    inputs["matches"] = len(state["matches"])
                if inputs:
                    fields["input"] = inputs
            elif isinstance(kwargs.get("query"), str):
                fields["input"] = {"query_chars": len(kwargs["query"])}
            if kind == "embedding":
                fields["model"] = args[0].model_name
            with observation(name, kind, **fields) as span:
                result = await fn(*args, **kwargs)
                if span is not None:
                    update(span, output=summary(result))
                return result
        return wrapped
    return decorate


async def run_graph(name, user, session, graph, state, *, config):
    inputs = {"resume": not isinstance(state, dict)}
    if isinstance(state, dict):
        for key in ("current_task", "user_query", "customer_message"):
            if isinstance(state.get(key), str):
                inputs["message_chars"] = len(state[key])
                break
    with observation(name, "agent", user=user, session=session, input=inputs) as span:
        result = await graph.ainvoke(state, config=config)
        if span is not None:
            update(span, output=summary(result))
        return result


async def generate(adapter, operation, prompt, schema=None):
    with observation(operation, "generation", model=adapter.model,
                     metadata={"provider": adapter.provider_name},
                     input={"prompt_chars": len(prompt)}) as span:
        if schema is None:
            result = await adapter.generate_text(prompt)
        else:
            result = await adapter.generate_structured(prompt, schema)
        if span is not None:
            usage = {k: n for k, n in (("input", result.input_tokens), ("output", result.output_tokens))
                     if n is not None}
            output = {"schema": schema.__name__} if schema else {"text_chars": len(result.value)}
            update(span, usage_details=usage or None, output=output)
        return result
