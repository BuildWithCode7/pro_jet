import json
import uuid
from typing import Any

from langchain_core.tools import tool
from langgraph.types import interrupt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.search_agent.shopping import bounds, direct_query, inr
from app.agents.search_agent.mock_handlers import mock_parse_search_query
from app.agents.search_agent.product_search import search_store_inventory
from app.agents.search_agent.search_schemas import ProductSearchQuery
from app.database import AsyncSessionLocal
from app.models.user import Organization


@tool
def human_assistance(query: str) -> str:
    """Request missing product details or assistance from the customer."""
    human_response = interrupt({
        "type": "clarification_needed",
        "question": query,
    })
    if isinstance(human_response, dict):
        return str(
            human_response.get("data")
            or human_response.get("product_details")
            or json.dumps(human_response)
        )
    return str(human_response)


def _format_tool_results(results: dict[str, Any]) -> str:
    """Format DB inventory search matches concisely for an LLM ToolMessage."""
    matches = results.get("matches") or []
    if not matches:
        return "No matching products found in the catalog."

    lines = [
        f"Catalog check: {results['exact_count']} exact, "
        f"{results['partial_count']} partial, "
        f"{results['out_of_stock_count']} out-of-stock:"
    ]
    for item in matches[:5]:
        missing = f" | Missing: {', '.join(item['missing_attributes'])}" if item["missing_attributes"] else ""
        lines.append(
            f"- {item['title']} (SKU: {item['sku']}, Brand: {item['brand']}): "
            f"{inr(item['price'])}, {item['stock_qty']} in stock [{item['availability_status']}]{missing}"
        )
    return "\n".join(lines)


def make_search_catalog_tool(db: AsyncSession, organization_id: str | uuid.UUID):
    """Build a DB-bound @tool for ToolNode-based search agents."""

    @tool
    async def search_catalog_tool(
        query: str,
        product_type: str | None = None,
        color: str | None = None,
        size: str | None = None,
        max_price: float | None = None,
        brand: str | None = None,
    ) -> str:
        """Search live ShopSphere inventory and check exact stock and variants (size, color, price)."""
        fallback = mock_parse_search_query(query)
        search_query = ProductSearchQuery(
            product_type=product_type or fallback.product_type,
            brand=brand or fallback.brand,
            color=color or fallback.color,
            size=size or fallback.size,
            max_price=max_price if max_price is not None else fallback.max_price,
            keywords=fallback.keywords,
        )
        search_query = direct_query(query) or search_query
        if limits := bounds(query):
            search_query.min_price, search_query.max_price = limits
        results = await search_store_inventory(
            db=db,
            organization_id=organization_id,
            query=search_query,
            limit=5,
        )
        return _format_tool_results(results)

    return search_catalog_tool


@tool
async def search_products(
    query: str,
    product_type: str | None = None,
    color: str | None = None,
    size: str | None = None,
    max_price: float | None = None,
    brand: str | None = None,
) -> str:
    """Search ShopSphere products using a standalone DB session (ideal for LangGraph Studio)."""
    fallback = mock_parse_search_query(query)
    search_query = ProductSearchQuery(
        product_type=product_type or fallback.product_type,
        brand=brand or fallback.brand,
        color=color or fallback.color,
        size=size or fallback.size,
        max_price=max_price if max_price is not None else fallback.max_price,
        keywords=fallback.keywords,
    )
    search_query = direct_query(query) or search_query
    if limits := bounds(query):
        search_query.min_price, search_query.max_price = limits
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Organization).limit(1))
        org = res.scalar_one_or_none()
        if not org:
            org = Organization(name="Nexora Technologies Demo Org")
            db.add(org)
            await db.flush()

        results = await search_store_inventory(
            db=db,
            organization_id=org.id,
            query=search_query,
            limit=5,
        )
        return _format_tool_results(results)
