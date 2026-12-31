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
from app.dependencies import get_audit_service, get_current_user, require_role
from app.models.ecommerce import Order, Product, ProductReview
from app.models.user import User
from app.services.audit import AuditService
from app.services.ecommerce_seed import ensure_store_seeded
from app.api.schemas.ecommerce import QuoteRequest
from app.config import get_settings
from app.services.checkout import prepare_cart
from app.services.inventory import cancel_purchase
from app.services.replenishment import stock_plan
from app.agents.order_agent.order_service import NON_CANCELLABLE_STATUSES, find_order
from app.services.returns import evaluate_return_eligibility, request_return
from app.services.payments import open_session, stripe_event


router = APIRouter()
router.add_api_route("/payments/stripe", stripe_event, methods=["POST"])


def payment_methods():
    return ["card", "upi", "netbanking", "cod"] if get_settings().demo else ["card", "cod"]


@router.post("/quote")
async def quote(payload: QuoteRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await ensure_store_seeded(db, user.organization_id)
    totals, _, _ = await prepare_cart(db, user.organization_id, payload)
    return {**totals, "payment_methods": payment_methods(), "demo": get_settings().demo}


@router.get("/inventory/replenishment")
async def replenishment(
    lead: int = Query(7, ge=1, le=90),
    buffer: int = Query(3, ge=0, le=30),
    scenario: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["approver"])),
):
    """Preview reorder quantities without writing stock or creating purchase orders."""
    return await stock_plan(db, user.organization_id, lead, buffer, scenario)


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


@router.get("/outfits", response_model=list[list[ProductOut]])
async def outfits(
    prompt: str = Query("", max_length=300),
    size: str = Query("", max_length=12),
    waist: str = Query("", max_length=12),
    keep: str = Query("", max_length=150),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.agents.stylist import stylist

    await ensure_store_seeded(db, current_user.organization_id)
    rows = await db.scalars(select(Product).where(
        Product.organization_id == current_user.organization_id,
        Product.category == "Fashion & Apparel", Product.stock_qty > 0,
    ))
    result = await stylist.ainvoke(dict(products=list(rows), prompt=prompt,
                                       size=size, waist=waist, keep=keep))
    return result["looks"]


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
        # Match colour, material and product words even when separated in the title.
        fields = (Product.title, Product.brand, Product.category, Product.subcategory,
                  Product.description, Product.sku)
        for word in q.strip().split(maxsplit=11):
            stmt = stmt.where(or_(*(column.icontains(word, autoescape=True) for column in fields)))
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

    settings = get_settings()
    if payload.payment_method not in payment_methods():
        raise HTTPException(400, "Unsupported payment method")
    totals, order_items, max_delivery_days = await prepare_cart(
        db, current_user.organization_id, payload, reserve=True
    )
    now = datetime.now(timezone.utc)
    order_num = f"ORD-{now.strftime('%Y')}-{uuid.uuid4().hex[:16].upper()}"
    trk_num = f"TRK-SS-{uuid.uuid4().hex[:7].upper()}"
    eta = (now + timedelta(days=max_delivery_days)).strftime("%a, %b %d")
    payment_status = "pending_cod" if payload.payment_method == "cod" else ("paid" if settings.demo else "pending_payment")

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
        status="awaiting_payment" if payment_status == "pending_payment" else "placed",
        **totals,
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
    checkout_url = None
    if payment_status == "pending_payment":
        order.tracking_events = []
        await db.flush()
        checkout_url = await open_session(db, order)
    await db.flush()

    await audit_service.record(
        db=db,
        organization_id=current_user.organization_id,
        action="order_placed" if not checkout_url else "payment_started",
        actor_id=current_user.id,
        entity_type="order",
        entity_id=order.id,
        details={"order_number": order.order_number, "total_amount": order.total_amount},
    )

    loaded = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.returns))
            .where(Order.id == order.id)
        )
    ).scalar_one()
    loaded.checkout_url = checkout_url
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
    order = await find_order(db, current_user.organization_id, order_ref)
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
    if order.status in NON_CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot cancel order in status '{order.status}'. Use Return Request after delivery.",
        )

    await cancel_purchase(db, order, payload.reason)
    return await get_order_detail(order_ref, db, current_user)


@router.patch("/products/{slug_or_id}/stock", response_model=ProductOut)
async def update_product_stock(
    slug_or_id: str,
    payload: ProductStockUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(["approver"])),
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
    current_user: User = Depends(require_role(["approver"])),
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
    check = evaluate_return_eligibility(order)
    if not check["eligible"]:
        raise HTTPException(409, check["reason"])
    return await request_return(db, order, payload.reason.strip(), payload.resolution_type, payload.comments)
