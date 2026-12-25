from typing import Any
from pydantic import BaseModel, Field


class ProductSearchQuery(BaseModel):
    product_type: str | None = None  # e.g., hoodie, jeans, sneakers, whey protein, bp monitor, headphones
    category: str | None = None      # Electronics, Mobiles & Laptops, Fashion & Apparel, Health & Medical, Workout Supplements, Home & Kitchen
    brand: str | None = None
    color: str | None = None
    size: str | None = None          # e.g., S, M, L, XL, 32W, US 9, 2kg, 500g, 256GB
    flavor_or_edition: str | None = None
    keywords: list[str] = Field(default_factory=list)
    min_price: float | None = None
    max_price: float | None = None
    in_stock_only: bool = False
    cheapest: bool = False
    needs_clarification: bool = False
    clarifying_question: str | None = None


class SearchAgentAnswer(BaseModel):
    summary_reply: str
    availability_verdict: str  # available, partial_match, out_of_stock, not_found, clarification_needed
    follow_up_suggestions: list[str] = Field(default_factory=list)


class ProductSearchMatch(BaseModel):
    id: str
    slug: str
    sku: str
    title: str
    brand: str
    category: str
    subcategory: str
    price: float
    mrp: float
    discount_percent: int
    rating: float
    review_count: int
    stock_qty: int
    image_url: str
    variants: list[dict[str, Any]] = Field(default_factory=list)
    specs: dict[str, Any] = Field(default_factory=dict)
    warranty_months: int
    return_window_days: int
    delivery_days: int
    cash_on_delivery: bool
    availability_status: str   # available, partial_match, out_of_stock
    availability_reason: str
    matched_attributes: list[str] = Field(default_factory=list)
    missing_attributes: list[str] = Field(default_factory=list)
