import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.schemas.ecommerce import (
    CancelOrderRequest,
    CheckoutRequest,
    CreateReturnRequest,
    OrderOut,
    ProductCreateRequest,
    ProductDetailOut,
    ProductOut,
    ProductReviewOut,
    ProductStockUpdateRequest,
    ReturnRequestOut,
    ReviewCreateRequest,
    StoreCatalogMetaOut,
    StoreCategorySummary,
)
from app.database import get_db
from app.dependencies import get_audit_service, get_current_user
from app.models.ecommerce import Order, OrderItem, Product, ProductReview, ReturnRequest
from app.models.user import User
from app.services.audit import AuditService
from app.services.ecommerce_seed import ensure_store_seeded

router = APIRouter()

COUPON_RATES = {
    "WELCOME10": ("percent", 0.10),
    "SAVE50": ("flat_over_300", 50.0),
    "FREESHIP": ("free_ship", 0.0),
}


@router.get("/meta", response_model=StoreCatalogMetaOut)
async def get_catalog_meta(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    cat_q = (
        select(Product.category, func.count(Product.id))
        .where(Product.organization_id == current_user.organization_id)
        .group_by(Product.category)
        .order_by(func.count(Product.id).desc())
    )
    cat_rows = (await db.execute(cat_q)).all()
    brand_q = (
        select(Product.brand)
        .where(Product.organization_id == current_user.organization_id)
        .distinct()
        .order_by(Product.brand.asc())
    )
    brands = list((await db.execute(brand_q)).scalars().all())
    categories = [StoreCategorySummary(name=row[0], count=row[1]) for row in cat_rows]
    return StoreCatalogMetaOut(
        categories=categories,
        brands=brands,
        total_products=sum(c.count for c in categories),
    )


@router.get("/products", response_model=list[ProductOut])
async def list_products(
    q: str | None = Query(None),
    category: str | None = Query(None),
    brand: str | None = Query(None),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    featured_only: bool = Query(False),
    deals_only: bool = Query(False),
    sort: str = Query("featured"),  # featured, price_asc, price_desc, rating_desc, discount_desc
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)

    stmt = select(Product).where(Product.organization_id == current_user.organization_id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Product.title.ilike(pattern),
                Product.brand.ilike(pattern),
                Product.category.ilike(pattern),
                Product.subcategory.ilike(pattern),
                Product.description.ilike(pattern),
            )
        )
    if category and category != "All":
        stmt = stmt.where(Product.category == category)
    if brand and brand != "All":
        stmt = stmt.where(Product.brand == brand)
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    if min_rating is not None:
        stmt = stmt.where(Product.rating >= min_rating)
    if featured_only:
        stmt = stmt.where(Product.is_featured.is_(True))
    if deals_only:
        stmt = stmt.where(Product.discount_percent >= 25)

    if sort == "price_asc":
        stmt = stmt.order_by(Product.price.asc())
    elif sort == "price_desc":
        stmt = stmt.order_by(Product.price.desc())
    elif sort == "rating_desc":
        stmt = stmt.order_by(Product.rating.desc(), Product.review_count.desc())
    elif sort == "discount_desc":
        stmt = stmt.order_by(Product.discount_percent.desc())
    else:
        stmt = stmt.order_by(Product.is_featured.desc(), Product.is_bestseller.desc(), Product.rating.desc())

    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.get("/products/{slug_or_id}", response_model=ProductDetailOut)
async def get_product_detail(
    slug_or_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    stmt = (
        select(Product)
        .options(selectinload(Product.reviews))
        .where(Product.organization_id == current_user.organization_id)
    )
    try:
        pid = uuid.UUID(slug_or_id)
        stmt = stmt.where(Product.id == pid)
    except ValueError:
        stmt = stmt.where(Product.slug == slug_or_id)

    prod = (await db.execute(stmt)).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    return prod


@router.post("/products/{slug_or_id}/reviews", response_model=ProductReviewOut)
async def add_product_review(
    slug_or_id: str,
    payload: ReviewCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Product).where(Product.organization_id == current_user.organization_id)
    try:
        pid = uuid.UUID(slug_or_id)
        stmt = stmt.where(Product.id == pid)
    except ValueError:
        stmt = stmt.where(Product.slug == slug_or_id)

    prod = (await db.execute(stmt)).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    rev = ProductReview(
        organization_id=current_user.organization_id,
        product_id=prod.id,
        reviewer_name=payload.reviewer_name.strip(),
        rating=payload.rating,
        title=payload.title.strip(),
        comment=payload.comment.strip(),
        verified_purchase=True,
    )
    db.add(rev)

    # Update rolling product rating & count
    total_points = prod.rating * prod.review_count + payload.rating
    prod.review_count += 1
    prod.rating = round(total_points / prod.review_count, 2)

    await db.commit()
    await db.refresh(rev)
    return rev


@router.post("/orders", response_model=OrderOut)
async def create_order(
    payload: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    audit_service: AuditService = Depends(get_audit_service),
):
    await ensure_store_seeded(db, current_user.organization_id)

    product_ids = [item.product_id for item in payload.items]
    res = await db.execute(
        select(Product).where(
            Product.id.in_(product_ids),
            Product.organization_id == current_user.organization_id,
        )
    )
    products_map = {p.id: p for p in res.scalars().all()}

    subtotal = 0.0
    max_delivery_days = 1
    order_items: list[OrderItem] = []

    for req_item in payload.items:
        prod = products_map.get(req_item.product_id)
        if not prod:
            raise HTTPException(status_code=404, detail=f"Product {req_item.product_id} not found")
        if prod.stock_qty < req_item.quantity:
            raise HTTPException(
                status_code=409,
                detail=f"Insufficient stock for {prod.title} (available: {prod.stock_qty})",
            )

        prod.stock_qty -= req_item.quantity
        line_total = round(prod.price * req_item.quantity, 2)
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

    coupon = (payload.coupon_code or "").strip().upper() or None
    discount_amount = 0.0
    force_free_ship = False
    if coupon:
        if coupon not in COUPON_RATES:
            raise HTTPException(status_code=400, detail=f"Invalid promo code: {coupon}")
        kind, val = COUPON_RATES[coupon]
        if kind == "percent":
            discount_amount = round(subtotal * val, 2)
        elif kind == "flat_over_300":
            if subtotal < 300:
                raise HTTPException(status_code=400, detail="Coupon SAVE50 requires a subtotal of at least $300")
            discount_amount = val
        elif kind == "free_ship":
            force_free_ship = True

    discounted_sub = max(0.0, subtotal - discount_amount)
    shipping_fee = 0.0 if (force_free_ship or discounted_sub >= 50.0) else 6.99
    tax_amount = round(discounted_sub * 0.08, 2)
    total_amount = round(discounted_sub + shipping_fee + tax_amount, 2)

    now = datetime.now(timezone.utc)
    order_num = f"ORD-{now.strftime('%Y')}-{uuid.uuid4().hex[:5].upper()}"
    trk_num = f"TRK-SS-{uuid.uuid4().hex[:7].upper()}"
    eta = (now + timedelta(days=max_delivery_days)).strftime("%a, %b %d")
    payment_status = "pending_cod" if payload.payment_method == "cod" else "paid"

    order = Order(
        id=uuid.uuid4(),
        order_number=order_num,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email.strip(),
        customer_phone=payload.customer_phone.strip(),
        shipping_address=payload.shipping_address.model_dump(),
        payment_method=payload.payment_method,
        payment_status=payment_status,
        status="placed",
        coupon_code=coupon,
        subtotal=round(subtotal, 2),
        discount_amount=discount_amount,
        shipping_fee=shipping_fee,
        tax_amount=tax_amount,
        total_amount=total_amount,
        carrier="ShopSphere Express",
        tracking_number=trk_num,
        estimated_delivery=eta,
        tracking_events=[
            {
                "status": "placed",
                "title": "Order Placed",
                "location": f"{payload.shipping_address.city}, {payload.shipping_address.state}",
                "detail": f"Order confirmed ({'Cash on Delivery' if payment_status == 'pending_cod' else 'Paid online'})",
                "timestamp": now.isoformat(),
            },
            {
                "status": "confirmed",
                "title": "Order Received by Warehouse",
                "location": "Regional Fulfillment Center",
                "detail": f"Estimated arrival: {eta}",
                "timestamp": now.isoformat(),
            },
        ],
    )
    order.items = order_items
    db.add(order)
    await db.commit()

    await audit_service.record(
        db=db,
        organization_id=current_user.organization_id,
        action="order_placed",
        actor_id=current_user.id,
        entity_type="order",
        entity_id=order.id,
        details={"order_number": order.order_number, "total_amount": total_amount},
    )

    loaded = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.returns))
            .where(Order.id == order.id)
        )
    ).scalar_one()
    return loaded


@router.get("/orders", response_model=list[OrderOut])
async def list_orders(
    email: str | None = Query(None),
    order_number: str | None = Query(None),
    status: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.returns))
        .where(Order.organization_id == current_user.organization_id)
        .order_by(Order.created_at.desc())
    )
    if email and email.strip():
        stmt = stmt.where(Order.customer_email.ilike(f"%{email.strip()}%"))
    if order_number and order_number.strip():
        stmt = stmt.where(Order.order_number.ilike(f"%{order_number.strip()}%"))
    if status and status != "all":
        stmt = stmt.where(Order.status == status)

    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.get("/orders/{order_ref}", response_model=OrderOut)
async def get_order_detail(
    order_ref: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.returns))
        .where(Order.organization_id == current_user.organization_id)
    )
    try:
        oid = uuid.UUID(order_ref)
        stmt = stmt.where(Order.id == oid)
    except ValueError:
        stmt = stmt.where(func.upper(Order.order_number) == order_ref.strip().upper())

    order = (await db.execute(stmt)).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("/orders/{order_ref}/cancel", response_model=OrderOut)
async def cancel_order(
    order_ref: str,
    payload: CancelOrderRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await get_order_detail(order_ref, db, current_user)
    if order.status in ("delivered", "cancelled", "refunded", "return_requested"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot cancel order in status '{order.status}'. Use Return Request after delivery.",
        )

    now = datetime.now(timezone.utc)
    order.status = "cancelled"
    if order.payment_status == "paid":
        order.payment_status = "refunded"

    # Restore ordered inventory stock cleanly
    for item in order.items:
        if item.product_id:
            prod = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar_one_or_none()
            if prod:
                prod.stock_qty += item.quantity

    events = list(order.tracking_events or [])
    events.append(
        {
            "status": "cancelled",
            "title": "Order Cancelled by Customer",
            "location": "ShopSphere Online Portal",
            "detail": f"Reason: {payload.reason}. {'Refund initiated to original payment method.' if order.payment_status == 'refunded' else 'No charge collected.'}",
            "timestamp": now.isoformat(),
        }
    )
    order.tracking_events = events
    await db.commit()
    return await get_order_detail(order_ref, db, current_user)


@router.patch("/products/{slug_or_id}/stock", response_model=ProductOut)
async def update_product_stock(
    slug_or_id: str,
    payload: ProductStockUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    stmt = select(Product).where(Product.organization_id == current_user.organization_id)
    try:
        pid = uuid.UUID(slug_or_id)
        stmt = stmt.where(Product.id == pid)
    except ValueError:
        stmt = stmt.where(Product.slug == slug_or_id)

    prod = (await db.execute(stmt)).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    prod.stock_qty = payload.stock_qty
    await db.commit()
    await db.refresh(prod)
    return prod


@router.post("/products", response_model=ProductOut)
async def create_product(
    payload: ProductCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await ensure_store_seeded(db, current_user.organization_id)
    raw_slug = "-".join(payload.title.lower().split()[:5])
    clean_slug = "".join(ch if (ch.isalnum() or ch == "-") else "-" for ch in raw_slug).strip("-")
    slug = f"{clean_slug}-{uuid.uuid4().hex[:4]}"
    discount = max(0, int(round((1 - (payload.price / max(payload.mrp, payload.price))) * 100)))

    prod = Product(
        id=uuid.uuid4(),
        organization_id=current_user.organization_id,
        slug=slug,
        sku=payload.sku.strip().upper(),
        title=payload.title.strip(),
        brand=payload.brand.strip(),
        category=payload.category.strip(),
        subcategory=payload.subcategory.strip(),
        description=payload.description.strip(),
        highlights=payload.highlights or ["Verified ShopSphere Seller Inventory"],
        specs=payload.specs or {"SKU": payload.sku.strip().upper(), "Stock": f"{payload.stock_qty} units"},
        variants=payload.variants,
        price=payload.price,
        mrp=max(payload.mrp, payload.price),
        discount_percent=discount,
        rating=4.5,
        review_count=0,
        stock_qty=payload.stock_qty,
        image_url=payload.image_url,
        gallery_urls=[payload.image_url],
        seller_name=payload.seller_name,
        badge=payload.badge,
        delivery_days=payload.delivery_days,
        free_delivery=True,
        cash_on_delivery=True,
        return_window_days=payload.return_window_days,
        warranty_months=payload.warranty_months,
        is_featured=False,
        is_bestseller=False,
    )
    db.add(prod)
    await db.commit()
    await db.refresh(prod)
    return prod


@router.post("/orders/{order_ref}/return", response_model=ReturnRequestOut)
async def create_return_request(
    order_ref: str,
    payload: CreateReturnRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = await get_order_detail(order_ref, db, current_user)
    if order.status != "delivered":
        raise HTTPException(
            status_code=409,
            detail=f"Returns can only be requested for delivered orders (current status: {order.status}).",
        )

    ret = ReturnRequest(
        id=uuid.uuid4(),
        organization_id=current_user.organization_id,
        order_id=order.id,
        order_number=order.order_number,
        customer_email=order.customer_email,
        reason=payload.reason.strip(),
        resolution_type=payload.resolution_type,
        comments=payload.comments,
        status="requested",
        refund_amount=order.total_amount,
    )
    db.add(ret)

    now = datetime.now(timezone.utc)
    order.status = "return_requested"
    events = list(order.tracking_events or [])
    events.append(
        {
            "status": "return_requested",
            "title": f"{payload.resolution_type.title()} Requested",
            "location": "Customer Portal",
            "detail": f"Reason: {payload.reason}. Pickup scheduled within 48 hours.",
            "timestamp": now.isoformat(),
        }
    )
    order.tracking_events = events

    await db.commit()
    await db.refresh(ret)
    return ret
