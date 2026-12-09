# ShopSphere — E-Commerce Marketplace & Customer Support Bot Platform

An Amazon / Flipkart-style multi-category e-commerce web application built with **Next.js + Tailwind CSS** and **FastAPI + PostgreSQL/SQLite + pgvector**, paired with a governed **Customer Support Bot** (LangGraph + Groq / Gemini / Ollama + local Sentence Transformers `all-MiniLM-L6-v2`).

## Phase 1: E-Commerce Storefront Capabilities
- **Amazon / Flipkart Storefront Home (`/`)**: Hero promo carousel, quick-department strip, category cards, live search bar, multi-facet filter sidebar (category, brand, price presets, min rating, deals toggle, in-stock filter, wishlist), and sorting (`featured`, `price_asc`, `price_desc`, `rating_desc`, `discount_desc`).
- **AI-Photographed Multi-Category Catalog**: 60 seeded products across **Electronics**, **Mobiles & Laptops**, **Fashion & Apparel**, **Health & Medical**, **Workout Supplements**, and **Home & Kitchen** with studio product photos & curated bundles (`frontend/public/products/*.jpg`), real-time `stock_qty` tracking, SKUs, specs, variants, MRP vs sale pricing, and verified reviews.
- **Product Detail Pages (`/products/[slug]`)**: Interactive color/size/storage variant selectors, live stock status, ZIP delivery availability check, bank & promo offers box, complete Product Information & Stock matrix, highlights, technical spec tables, Amazon-style Buy Box (**Add to Cart** & **Buy Now**), and live review submission.
- **Seller Inventory & Stock Desk (`/inventory`)**: Live warehouse unit editor (`PATCH /api/v1/store/products/{slug}/stock`) and new listing publisher (`POST /api/v1/store/products`).
- **Slide-Over Cart Drawer & Checkout (`/checkout`)**: Persistent cart & wishlist, free-shipping progress meter (`$50+`), quantity controls, promo code support (`WELCOME10`, `SAVE50`, `FREESHIP`), shipping address & payment methods (Card, UPI, NetBanking, COD), and instant Order Confirmation receipt.
- **Orders & Live Shipment Tracking (`/orders`)**: Search by `ORD-...` order number, visual 6-step shipment stepper (`Placed -> Confirmed -> Packed -> Shipped -> Out for Delivery -> Delivered`), carrier tracking timeline (`ORD-2026-1001` through `ORD-2026-1004` pre-seeded), one-click **Cancel Order** (with automatic stock restoration), and **Return / Replace** workflow.

## Phase 2: Multi-Agent Store & Support System
- **Agent #1 — Product Search & Availability Agent (`/search-agent`, `POST /api/v1/agents/search`)**: LangGraph workflow (`parse_query` → `ask_clarification(interrupt)` | `execute_search` → `compose_answer`) that extracts product type, color, size, flavor/edition, brand, and price budget, queries live database stock & variant availability across all 60 SKUs, and surfaces exact matches, partial alternatives, or out-of-stock status directly in UI and chat.
- **Governed Support & Escalation Agent (`/chat`, `/inbox`, `/knowledge`)**: Live Customer Chat & Floating Widget automatically route product availability questions to the Search Agent while routing SLA, billing, refund, and security queries through RAG (`all-MiniLM-L6-v2` + `pgvector`), deterministic citation validation, and SHA-256 hash-bound human escalation gates.

---

## Setup & Running Locally

### 1. Backend Environment (`backend/.env`)
```bash
cd backend
cp .env.example .env
```
To use **Groq API free tier**, set in `backend/.env`:
```env
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=openai/gpt-oss-20b
LLM_MODEL=openai/gpt-oss-20b
```
For offline local SQLite/PostgreSQL testing without Docker:
If PostgreSQL isn't running locally yet, you can also point `DATABASE_URL=sqlite+aiosqlite:///./shopsphere_dev.db` in `backend/.env` (or start Postgres via `cd infrastructure && docker compose up -d postgres redis`).

### 2. Run Backend (Port 8000)
```powershell
cd g:\My Drive\pro_jet
.\start_backend.bat
```

### 3. Run Frontend Storefront (Port 3000)
```powershell
cd g:\My Drive\pro_jet
.\start_frontend.bat
```

### 4. Run Tests (Offline, Zero Paid Keys)
```powershell
$env:PYTHONPATH="backend"; python -m pytest backend\tests -v
```
