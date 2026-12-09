# ShopSphere E-Commerce & Customer Support API Reference

Base URL: `/api/v1`

## E-Commerce Storefront
- `GET /api/v1/store/meta`: Category counts, brands, and catalog summary (auto-seeds storefront on first run).
- `GET /api/v1/store/products`: Filterable/sortable product catalog (`q`, `category`, `brand`, `min_price`, `max_price`, `min_rating`, `featured_only`, `deals_only`, `sort`).
- `GET /api/v1/store/products/{slug_or_id}`: Full product details, highlights, specs, variants, and customer reviews.
- `POST /api/v1/store/products/{slug_or_id}/reviews`: Submit verified customer review and update rolling rating.
- `POST /api/v1/store/orders`: Place order from cart items with promo codes (`WELCOME10`, `SAVE50`, `FREESHIP`), inventory check, and carrier tracking initialization.
- `GET /api/v1/store/orders`: List/search orders (`email`, `order_number`, `status`).
- `GET /api/v1/store/orders/{order_ref}`: Detailed order status, items, and carrier tracking timeline.
- `POST /api/v1/store/orders/{order_ref}/cancel`: Cancel active shipment and mark refund state.
- `POST /api/v1/store/orders/{order_ref}/return`: Request refund or replacement for delivered orders.

## AI Agents
- `POST /api/v1/agents/search`: Agent #1 (Product Search & Availability Agent) — extracts type, size, color, flavor, brand, and price via LangGraph, checks live warehouse stock & variants, and returns availability verdict with matched product details.

## Customer Support Bot
- `POST /api/v1/support/chat`: Customer live chat turn (triage, KB retrieval, grounded reply or escalation).
- `POST /api/v1/support/tickets`: Submit support ticket and generate grounded AI draft.
- `GET /api/v1/support/tickets`: List tickets for Agent Support Inbox (filterable by `status`, `priority`, `category`).
- `GET /api/v1/support/tickets/{id}`: Ticket messages, citations, triage metadata, and reply hash.
- `POST /api/v1/support/tickets/{id}/reply`: Customer follow-up / clarification answer.
- `POST /api/v1/support/tickets/{id}/agent-decision`: Human agent approves/edits reply bound to `reply_hash`.
- `GET /api/v1/support/analytics`: Ticket metrics and escalation statistics.

## Knowledge & Authentication
- `POST /api/v1/auth/register` / `POST /api/v1/auth/login` / `GET /api/v1/auth/me`
- `POST /api/v1/knowledge/sources` / `GET /api/v1/knowledge/sources` / `POST /api/v1/knowledge/sources/{id}/approve`
