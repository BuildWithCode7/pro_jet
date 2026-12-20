# ShopSphere deployment checklist

## Environment

Keep development data and production data in separate databases. Development, local and test environments simulate online payments and refunds, seed example orders and use in-memory checkpoints. Never expose these environments publicly.

Install Python dependencies in an isolated environment with `python -m pip install -r backend/requirements.txt`. Use Node 22.20 or compatible, run `npm ci` in frontend and build with `npm run build`. The Windows launch scripts are local development helpers. They use %LOCALAPPDATA%/ShopSphere to avoid syncing dependencies. The backend helper prefers the venv there if present.

Set these values using a secret manager before starting the backend.

```dotenv
APP_ENV=production
ALLOW_DEV_AUTO_AUTH=false
AUTH_PROVIDER=local
JWT_SECRET=<unique randomly generated secret of at least 32 characters>
DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>/<database>
STOREFRONT_URL=https://store.example.com
STRIPE_SECRET_KEY=<Stripe secret>
STRIPE_WEBHOOK_SECRET=<endpoint signing secret>
```

1. Use PostgreSQL with pgvector and pgcrypto. Back up existing data. From backend run `python -m alembic upgrade head`. Start one instance initially so the LangGraph saver can set up checkpoint tables. Protect and expire conversation data according to your retention policy.
2. Provision organizations, users and password hashes through trusted administration. Public registration is disabled outside demo mode. Use Account to sign in. Admins and approvers can update inventory. Production starts without the sample catalog.
3. Orders and agent lookups are scoped to an organization. Only provision trusted members who may see all orders in their organization. Public multi-customer deployment requires per-customer isolation throughout the store, agents and support workflows.
4. Run `python -m uvicorn app.main:app` behind HTTPS. Serve the frontend with `npm start`. The default Next rewrite expects the API on loopback port 8000. Set NEXT_PUBLIC_API_URL at build time for separate hosts. Configure rate limits, request sizes, logging, backups and alerts at deployment.
5. Configure Stripe to send checkout.session.completed, checkout.session.expired and refund.updated to `/api/v1/store/payments/stripe`. Preserve the raw request body. Use separate signing secrets per environment. Production supports USD card payments and cash on delivery. UPI and net banking remain demo-only. Tax and shipping still reflect the sample store policy.
6. Rehearse a test-mode purchase, interrupted checkout, expiry, refund, webhook retry and simultaneous purchase of the last unit. Pending sessions reserve stock until Stripe sends an expiry event. Monitor pending orders and refunds, investigate failed webhooks and reconcile against Stripe before retrying. Return requests require a separate approval and fulfillment process.
7. Verify migrations against a copy of production, restart the API during an agent conversation and verify resumption. Test restoring a backup. Review payment reconciliation, tax rules, user access and operational monitoring before enabling live payments.

## Automated checks

From the repository root run `python -m pytest backend/tests -q`. From frontend run `npm test` and `npm run build`. The default backend suite uses SQLite and simulated provider events. It does not certify PostgreSQL concurrency or real payment processing.
