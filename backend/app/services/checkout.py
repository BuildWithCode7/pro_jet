from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from app.models.ecommerce import Product, OrderItem
from app.services.inventory import reserve_stock


def money(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


COUPON_RATES = {
    "WELCOME10": ("percent", 0.10),
    "SAVE50": ("flat_over_300", 50.0),
    "FREESHIP": ("free_ship", 0.0),
}


def calculate_totals(subtotal, coupon_code):
    subtotal = money(subtotal)
    coupon = (coupon_code or "").strip().upper() or None
    discount_amount = 0.0
    force_free_ship = False
    if coupon:
        if coupon not in COUPON_RATES:
            raise HTTPException(status_code=400, detail=f"Invalid promo code: {coupon}")
        kind, val = COUPON_RATES[coupon]
        if kind == "percent":
            discount_amount = money(Decimal(str(subtotal)) * Decimal(str(val)))
        elif kind == "flat_over_300":
            if subtotal < 300:
                raise HTTPException(status_code=400, detail="Coupon SAVE50 requires a subtotal of at least $300")
            discount_amount = val
        elif kind == "free_ship":
            force_free_ship = True

    discounted_sub = money(max(0.0, subtotal - discount_amount))
    shipping_fee = 0.0 if (force_free_ship or discounted_sub >= 50.0) else 6.99
    tax_amount = money(Decimal(str(discounted_sub)) * Decimal("0.08"))
    total_amount = money(discounted_sub + shipping_fee + tax_amount)

    return dict(subtotal=subtotal, coupon_code=coupon, discount_amount=discount_amount,
                shipping_fee=shipping_fee, tax_amount=tax_amount, total_amount=total_amount)


async def prepare_cart(db, organization_id, payload, reserve=False):
    product_ids = [item.product_id for item in payload.items]
    res = await db.execute(
        select(Product).where(
            Product.id.in_(product_ids),
            Product.organization_id == organization_id,
        )
    )
    products_map = {p.id: p for p in res.scalars().all()}

    quantities = Counter()
    subtotal = 0.0
    max_delivery_days = 1
    order_items: list[OrderItem] = []

    for req_item in payload.items:
        prod = products_map.get(req_item.product_id)
        if not prod:
            raise HTTPException(status_code=404, detail=f"Product {req_item.product_id} not found")
        quantities[prod.id] += req_item.quantity
        if prod.stock_qty < quantities[prod.id]:
            raise HTTPException(
                status_code=409,
                detail=f"Insufficient stock for {prod.title} (available: {prod.stock_qty})",
            )

        line_total = money(Decimal(str(prod.price)) * req_item.quantity)
        subtotal += line_total
        max_delivery_days = max(max_delivery_days, prod.delivery_days)

        order_items.append(
            OrderItem(
                product_id=prod.id,
                product_title=prod.title,
                product_slug=prod.slug,
                sku=prod.sku,
                image_url=prod.image_url,
                unit_price=prod.price,
                mrp=prod.mrp,
                quantity=req_item.quantity,
                selected_variant=req_item.selected_variant,
                line_total=line_total,
                return_window_days=prod.return_window_days,
                warranty_months=prod.warranty_months,
            )
        )

    totals = calculate_totals(subtotal, payload.coupon_code)
    if reserve:
        if payload.expected_total is not None and totals["total_amount"] != payload.expected_total:
            raise HTTPException(409, "Total changed. Refresh checkout before ordering.")
        await reserve_stock(db, products_map, quantities)
    return totals, order_items, max_delivery_days
