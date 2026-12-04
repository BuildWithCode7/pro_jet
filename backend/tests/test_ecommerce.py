import httpx
import pytest

from app.config import get_settings
from app.database import get_db
from app.main import app


@pytest.mark.asyncio
async def test_ecommerce_catalog_checkout_tracking_and_returns(test_db, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    get_settings.cache_clear()

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Catalog metadata triggers automatic store seeding across all 6 departments (60 products)
            meta_res = await client.get("/api/v1/store/meta")
            assert meta_res.status_code == 200, meta_res.text
            meta = meta_res.json()
            assert meta["total_products"] >= 60
            category_names = {c["name"] for c in meta["categories"]}
            assert {
                "Electronics",
                "Mobiles & Laptops",
                "Fashion & Apparel",
                "Home & Kitchen",
                "Health & Medical",
                "Workout Supplements",
            }.issubset(category_names)

            # 2. Search, filter, and sort products + verify real AI .jpg images & stock present
            search_res = await client.get(
                "/api/v1/store/products",
                params={"category": "Electronics", "q": "Headphones", "sort": "price_asc"},
            )
            assert search_res.status_code == 200
            prods = search_res.json()
            assert len(prods) >= 1
            headphones = prods[0]
            assert headphones["image_url"].endswith(".jpg")
            assert headphones["stock_qty"] > 0
            slug = headphones["slug"]
            initial_stock = headphones["stock_qty"]

            # 3. Product detail & adding a customer review
            det_res = await client.get(f"/api/v1/store/products/{slug}")
            assert det_res.status_code == 200
            assert len(det_res.json()["reviews"]) >= 2

            rev_res = await client.post(
                f"/api/v1/store/products/{slug}/reviews",
                json={
                    "reviewer_name": "Jordan Lee",
                    "rating": 5,
                    "title": "Amazing ANC for flights",
                    "comment": "Blocked out engine hum completely on a 9 hour flight.",
                },
            )
            assert rev_res.status_code == 200
            assert rev_res.json()["reviewer_name"] == "Jordan Lee"

            # 4. Checkout with WELCOME10 promo code
            order_res = await client.post(
                "/api/v1/store/orders",
                json={
                    "customer_name": "Jordan Lee",
                    "customer_email": "jordan@example.com",
                    "customer_phone": "+1-555-0144",
                    "payment_method": "card",
                    "coupon_code": "WELCOME10",
                    "shipping_address": {
                        "full_name": "Jordan Lee",
                        "phone": "+1-555-0144",
                        "line1": "210 Market Street",
                        "city": "San Francisco",
                        "state": "CA",
                        "postal_code": "94105",
                        "country": "United States",
                    },
                    "items": [
                        {
                            "product_id": headphones["id"],
                            "quantity": 2,
                            "selected_variant": "Obsidian Black",
                        }
                    ],
                },
            )
            assert order_res.status_code == 200, order_res.text
            order_data = order_res.json()
            assert order_data["order_number"].startswith("ORD-")
            assert order_data["status"] == "placed"
            assert order_data["discount_amount"] > 0
            assert order_data["shipping_fee"] == 0.0
            assert len(order_data["tracking_events"]) == 2

            # Verify stock was deducted
            after_prod = (await client.get(f"/api/v1/store/products/{slug}")).json()
            assert after_prod["stock_qty"] == initial_stock - 2

            # 5. Cannot return active non-delivered order -> 409
            bad_ret = await client.post(
                f"/api/v1/store/orders/{order_data['order_number']}/return",
                json={"reason": "Wrong color", "resolution_type": "replacement"},
            )
            assert bad_ret.status_code == 409

            # 6. Cancel placed order -> transitions to cancelled, refunded, AND restores stock
            cancel_res = await client.post(
                f"/api/v1/store/orders/{order_data['order_number']}/cancel",
                json={"reason": "Ordered duplicate by mistake"},
            )
            assert cancel_res.status_code == 200
            assert cancel_res.json()["status"] == "cancelled"
            assert cancel_res.json()["payment_status"] == "refunded"

            restored_prod = (await client.get(f"/api/v1/store/products/{slug}")).json()
            assert restored_prod["stock_qty"] == initial_stock

            # Update stock via seller stock endpoint
            stock_res = await client.patch(
                f"/api/v1/store/products/{slug}/stock",
                json={"stock_qty": 77},
            )
            assert stock_res.status_code == 200
            assert stock_res.json()["stock_qty"] == 77

            # 7. Request return on seeded delivered order ORD-2026-1002
            deliv_ret = await client.post(
                "/api/v1/store/orders/ORD-2026-1002/return",
                json={
                    "reason": "Size feels slightly snug",
                    "resolution_type": "replacement",
                    "comments": "Prefer XL exchange",
                },
            )
            assert deliv_ret.status_code == 200, deliv_ret.text
            assert deliv_ret.json()["status"] == "requested"
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
