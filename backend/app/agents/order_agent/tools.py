import json
import uuid

from langchain_core.tools import tool
from langgraph.types import interrupt
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.order_agent.order_service import (
    cancel_order_record,
    find_order,
    list_customer_orders,
    serialize_order,
)


@tool
def human_assistance(query: str) -> str:
    """Pause and ask the customer for missing order details or cancellation confirmation."""
    response = interrupt({"type": "clarification_needed", "question": query})
    if isinstance(response, dict):
        return str(response.get("data") or response.get("order_number") or json.dumps(response))
    return str(response)


def make_order_tools(db: AsyncSession, organization_id: str | uuid.UUID):
    """Build DB-bound @tool functions for the Order Tracking & Cancellation ReAct agent."""

    @tool
    async def track_order_tool(order_number: str) -> str:
        """Track shipment status, carrier, tracking number, ETA, and items for an order (e.g. ORD-2026-1003)."""
        order = await find_order(db, organization_id, order_number)
        if not order:
            return f"Order '{order_number}' not found."
        return json.dumps(serialize_order(order), indent=2)

    @tool
    async def list_orders_tool(customer_email: str | None = None) -> str:
        """List recent customer orders with their statuses and totals."""
        orders = await list_customer_orders(db, organization_id, customer_email=customer_email)
        return json.dumps(orders, indent=2)

    @tool
    async def cancel_order_tool(order_number: str, reason: str = "Customer requested cancellation") -> str:
        """Cancel an eligible un-delivered order, restore warehouse stock, and update refund status."""
        _, _, message = await cancel_order_record(db, organization_id, order_number, reason=reason)
        return message

    return [track_order_tool, list_orders_tool, cancel_order_tool, human_assistance]
