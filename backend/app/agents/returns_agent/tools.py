import json
import uuid

from langchain_core.tools import tool
from langgraph.types import interrupt
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.order_agent.order_service import find_order
from app.agents.returns_agent.return_service import (
    DEFAULT_RETURN_POLICY,
    evaluate_return_eligibility,
    submit_return_request,
)


@tool
def human_assistance(query: str) -> str:
    """Pause and ask the customer for missing order number, return reason, or confirmation."""
    response = interrupt({"type": "clarification_needed", "question": query})
    if isinstance(response, dict):
        return str(response.get("data") or response.get("order_number") or json.dumps(response))
    return str(response)


def make_returns_tools(db: AsyncSession, organization_id: str | uuid.UUID):
    """Build DB-bound @tool functions for the Returns & Refund Policy ReAct agent."""

    @tool
    async def check_return_eligibility_tool(order_number: str) -> str:
        """Check whether an order is eligible for return or replacement and remaining return-window days."""
        order = await find_order(db, organization_id, order_number)
        if not order:
            return f"Order '{order_number}' was not found."
        return json.dumps(evaluate_return_eligibility(order), indent=2)

    @tool
    async def create_return_request_tool(
        order_number: str,
        reason: str = "Customer requested return",
        resolution_type: str = "refund",
    ) -> str:
        """Create a return or replacement request for an eligible delivered order."""
        _, _, _, message = await submit_return_request(
            db, organization_id, order_number, reason=reason, resolution_type=resolution_type
        )
        return message

    @tool
    def get_return_policy_tool() -> str:
        """Return ShopSphere standard return window, pickup SLA, and refund timeline policy."""
        return json.dumps(DEFAULT_RETURN_POLICY, indent=2)

    return [check_return_eligibility_tool, create_return_request_tool, get_return_policy_tool, human_assistance]
