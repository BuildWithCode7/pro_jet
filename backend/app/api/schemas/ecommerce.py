from datetime import datetime
from typing import Any
from uuid import UUID
from pydantic import BaseModel, Field


class ProductReviewOut(BaseModel):
    id: UUID
    reviewer_name: str
    rating: int
    title: str
    comment: str
    verified_purchase: bool
    helpful_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductOut(BaseModel):
    id: UUID
    slug: str
    sku: str
    title: str
    brand: str
    category: str
    subcategory: str
    description: str
    highlights: list[str]
    specs: dict[str, Any]
    variants: list[dict[str, Any]]
    price: float
    mrp: float
    discount_percent: int
    rating: float
    review_count: int
    stock_qty: int
    image_url: str
    gallery_urls: list[str]
    seller_name: str
    badge: str | None = None
    delivery_days: int
    free_delivery: bool
    cash_on_delivery: bool
    return_window_days: int
    warranty_months: int
    is_featured: bool
    is_bestseller: bool

    model_config = {"from_attributes": True}


class ProductDetailOut(ProductOut):
    reviews: list[ProductReviewOut] = Field(default_factory=list)


class ReviewCreateRequest(BaseModel):
    reviewer_name: str = Field(min_length=2, max_length=80)
    rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=2, max_length=140)
    comment: str = Field(min_length=4, max_length=2000)


class ShippingAddress(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=5, max_length=30)
    line1: str = Field(min_length=3, max_length=200)
    line2: str | None = None
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    postal_code: str = Field(min_length=3, max_length=20)
    country: str = Field(default="United States", max_length=80)


class OrderItemCreate(BaseModel):
    product_id: UUID
    quantity: int = Field(ge=1, le=20, default=1)
    selected_variant: str = "Standard"


class QuoteRequest(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1, max_length=100)
    coupon_code: str | None = None


class CheckoutRequest(BaseModel):
    expected_total: float | None = Field(default=None, ge=0)
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: str = Field(min_length=3, max_length=180)
    customer_phone: str = Field(default="+1-555-0199", max_length=30)
    shipping_address: ShippingAddress
    payment_method: str = Field(default="card")  # card, upi, netbanking, cod
    coupon_code: str | None = None
    items: list[OrderItemCreate] = Field(min_length=1, max_length=100)


class OrderItemOut(BaseModel):
    id: UUID
    product_id: UUID | None = None
    product_title: str
    product_slug: str
    sku: str
    image_url: str
    unit_price: float
    mrp: float
    quantity: int
    selected_variant: str
    line_total: float
    return_window_days: int
    warranty_months: int

    model_config = {"from_attributes": True}


class ReturnRequestOut(BaseModel):
    id: UUID
    order_number: str
    reason: str
    resolution_type: str
    comments: str | None = None
    status: str
    refund_amount: float
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: UUID
    order_number: str
    customer_name: str
    customer_email: str
    customer_phone: str
    shipping_address: dict[str, Any]
    payment_method: str
    checkout_url: str | None = None
    payment_status: str
    status: str
    coupon_code: str | None = None
    subtotal: float
    discount_amount: float
    shipping_fee: float
    tax_amount: float
    total_amount: float
    carrier: str
    tracking_number: str
    estimated_delivery: str
    tracking_events: list[dict[str, Any]]
    items: list[OrderItemOut] = Field(default_factory=list)
    returns: list[ReturnRequestOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="Changed my mind", min_length=2, max_length=500)


class CreateReturnRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=200)
    resolution_type: str = Field(default="refund")  # refund, replacement
    comments: str | None = None


class StoreCategorySummary(BaseModel):
    name: str
    count: int


class StoreCatalogMetaOut(BaseModel):
    categories: list[StoreCategorySummary]
    brands: list[str]
    total_products: int


class ProductStockUpdateRequest(BaseModel):
    stock_qty: int = Field(ge=0, le=10000)


class ProductCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    brand: str = Field(min_length=2, max_length=80)
    category: str = Field(min_length=2, max_length=80)
    subcategory: str = Field(default="General", max_length=80)
    sku: str = Field(min_length=3, max_length=40)
    description: str = Field(min_length=10, max_length=3000)
    price: float = Field(gt=0)
    mrp: float = Field(gt=0)
    stock_qty: int = Field(ge=0, le=10000, default=25)
    image_url: str = "/products/sonicpulse-anc-headphones.jpg"
    highlights: list[str] = Field(default_factory=list)
    specs: dict[str, Any] = Field(default_factory=dict)
    variants: list[dict[str, Any]] = Field(default_factory=list)
    seller_name: str = "ShopSphere Retail Assured"
    badge: str | None = None
    delivery_days: int = Field(ge=1, le=14, default=2)
    return_window_days: int = Field(ge=0, le=90, default=30)
    warranty_months: int = Field(ge=0, le=60, default=12)
