import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.tools.arxiv import ResearchRequest, ResearchError, research_turn
from app.database import get_db
from app.services.tracing import run_graph
from app.dependencies import get_audit_service, get_current_user, get_supervisor_graph
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.models.user import User
from app.services.audit import AuditService

router = APIRouter()


class SupervisorRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = None


class SupervisorResponse(BaseModel):
    thread_id: str
    active_agent: str
    reply: str
    matched_products: list[dict[str, Any]] = Field(default_factory=list)
    order: dict[str, Any] | None = None
    orders: list[dict[str, Any]] = Field(default_factory=list)
    return_record: dict[str, Any] | None = None
    policy_summary: dict[str, Any] = Field(default_factory=dict)
    papers: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)


@router.post("/supervisor", response_model=SupervisorResponse)
async def run_supervisor_agent(
    body: SupervisorRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    supervisor_graph=Depends(get_supervisor_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """Multi-Agent Supervisor entry point routing to Search, Order, Returns, or Support Agent."""
    thread_id = body.thread_id or f"sup_{uuid.uuid4().hex[:12]}"
    config = {"configurable": {"thread_id": f"supervisor:{user.organization_id}:{user.id}:{thread_id}"}}

    try:
        result = await run_graph("shopsphere-supervisor", user, thread_id, supervisor_graph,
            {
                "organization_id": str(user.organization_id),
                "user_id": str(user.id),
                "thread_id": thread_id,
                "current_task": body.query, "task_complete": False, "final_reply": "",
                "papers": [], "matched_products": [], "citations": [], "order_data": None,
                "orders_list": [], "return_record": None, "policy_summary": {}, "active_agent": "",
                "messages": [HumanMessage(content=body.query)],
            },
            config=config,
        )
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Supervisor agent failed: {exc}") from exc

    active = result.get("active_agent", "support_agent")
    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="supervisor_agent_query",
        entity_type="supervisor",
        details={"thread_id": thread_id, "active_agent": active},
    )

    return SupervisorResponse(
        thread_id=thread_id,
        active_agent=active,
        reply=result.get("final_reply", ""),
        matched_products=result.get("matched_products", []),
        order=result.get("order_data"),
        orders=result.get("orders_list", []),
        return_record=result.get("return_record"),
        policy_summary=result.get("policy_summary", {}),
        papers=result.get("papers", []),
        citations=result.get("citations", []),
    )


@router.post("/research")
async def research(body: ResearchRequest, user: User = Depends(get_current_user)):
    try:
        return await research_turn(user, body.query, body.sort, body.limit)
    except ValueError as exc:
        raise HTTPException(422, "Enter a public topic or arXiv ID.") from exc
    except ResearchError as exc:
        raise HTTPException(503, str(exc), headers={"Retry-After": "3"}) from exc
