"""Read-only stock coverage planning based on observed order quantities."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models.ecommerce import Order, OrderItem, Product

WINDOW = 28
MIN_ORDERS = 3
ACTIVE = ("placed", "confirmed", "packed", "shipped", "out_for_delivery", "delivered")
PRIORITY = ("empty", "urgent", "reorder", "watch", "covered")
# SKU, item, units on hand, net units ordered, distinct orders over 28 days.
SCENARIO = [
    ("DEMO-01", "USB-C charging cable", 8, 84, 60),
    ("DEMO-02", "Cotton T-shirt", 18, 56, 42),
    ("DEMO-03", "Wireless earbuds", 12, 14, 12),
    ("DEMO-04", "Steel water bottle", 0, 28, 24),
    ("DEMO-05", "Travel backpack", 2, 2, 1),
    ("DEMO-06", "Laptop stand", 0, 0, 0),
]


def plan_item(sku, title, stock, units, orders, lead, buffer):
    enough = orders >= MIN_ORDERS and units > 0
    target = (units * (lead + buffer) + WINDOW - 1) // WINDOW if enough else None
    if stock == 0:
        status = "empty"
    elif not enough:
        status = "watch"
    elif stock * WINDOW < units * lead:
        status = "urgent"
    elif stock < target:
        status = "reorder"
    else:
        status = "covered"
    return {
        "sku": sku, "title": title, "stock": stock, "units": units, "orders": orders,
        "cover": round(stock * WINDOW / units, 1) if enough else None,
        "suggested": max(0, target - stock) if enough else None, "status": status,
    }


async def stock_plan(db, organization_id, lead, buffer, scenario=False):
    now = datetime.now(timezone.utc)
    if scenario:
        data = SCENARIO
    else:
        demand = (
            select(OrderItem.product_id.label("pid"), func.sum(OrderItem.quantity).label("units"),
                   func.count(func.distinct(Order.id)).label("orders"))
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.organization_id == organization_id, Order.status.in_(ACTIVE),
                   Order.payment_status.in_(("paid", "pending_cod")),
                   Order.created_at >= now - timedelta(days=WINDOW), Order.created_at <= now)
            .group_by(OrderItem.product_id).subquery()
        )
        statement = (
            select(Product.sku, Product.title, Product.stock_qty,
                   func.coalesce(demand.c.units, 0), func.coalesce(demand.c.orders, 0))
            .outerjoin(demand, demand.c.pid == Product.id)
            .where(Product.organization_id == organization_id)
        )
        data = (await db.execute(statement)).all()
    rows = [plan_item(*row, lead, buffer) for row in data]
    rows.sort(key=lambda r: (PRIORITY.index(r["status"]), -(r["suggested"] or 0), r["sku"]))
    return {"scenario": scenario, "as_of": now, "window": WINDOW, "minimum_orders": MIN_ORDERS,
            "lead": lead, "buffer": buffer, "rows": rows}
