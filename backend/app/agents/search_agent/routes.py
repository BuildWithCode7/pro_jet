import uuid
from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.search_agent.api_schemas import SearchAgentRequest, SearchAgentResponse
from app.database import get_db
from app.services.tracing import run_graph
from app.dependencies import get_audit_service, get_current_user, get_search_graph
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.models.user import User
from app.services.audit import AuditService

router = APIRouter()


@router.post("/search", response_model=SearchAgentResponse)
async def run_product_search_agent(
    body: SearchAgentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    search_graph=Depends(get_search_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """
    Agent #1: Product Search & Availability Agent.
    Extracts natural-language criteria (type, size, color, flavor, brand, budget) via LangGraph,
    searches live store inventory, and reports exact stock & variant availability.
    """
    thread_id = body.thread_id or f"search_{uuid.uuid4().hex[:12]}"
    config = {"configurable": {"thread_id": f"search_agent:{user.organization_id}:{user.id}:{thread_id}"}}

    try:
        snapshot = await search_graph.aget_state(config)
        has_interrupt = bool(snapshot and getattr(snapshot, "next", None))
    except Exception:
        has_interrupt = False

    try:
        if has_interrupt:
            resume_payload = body.clarifications if body.clarifications else {"product_details": body.query}
            result = await run_graph("shopsphere-search", user, thread_id, search_graph, Command(resume=resume_payload), config=config)
        else:
            initial_state = {
                "messages": [HumanMessage(content=body.query)],
                "organization_id": str(user.organization_id),
                "user_id": str(user.id),
                "thread_id": thread_id,
                "user_query": body.query,
                "clarifications": body.clarifications or {},
                "workflow_status": "running",
            }
            result = await run_graph("shopsphere-search", user, thread_id, search_graph, initial_state, config=config)
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Search agent failed: {exc}") from exc

    interrupts = result.get("__interrupt__", [])
    if interrupts:
        intr = interrupts[0].value
        q_text = intr.get("question") or "What item, size, or color are you searching for?"
        return SearchAgentResponse(
            thread_id=thread_id,
            status="awaiting_clarification",
            reply=q_text,
            availability_verdict="clarification_needed",
            parsed_query=result.get("parsed_query", {}),
            clarifying_question=q_text,
        )

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="search_agent_query",
        entity_type="search",
        details={
            "thread_id": thread_id,
            "query": body.query[:120],
            "verdict": result.get("availability_verdict"),
            "matches": len(result.get("matches", [])),
        },
    )

    return SearchAgentResponse(
        thread_id=thread_id,
        status=result.get("workflow_status", "resolved"),
        reply=result.get("final_reply", ""),
        availability_verdict=result.get("availability_verdict", "not_found"),
        parsed_query=result.get("parsed_query", {}),
        total_catalog_checked=result.get("total_catalog_checked", 0),
        exact_count=result.get("exact_count", 0),
        partial_count=result.get("partial_count", 0),
        out_of_stock_count=result.get("out_of_stock_count", 0),
        matches=result.get("matches", []),
        follow_up_suggestions=result.get("follow_up_suggestions", []),
    )
