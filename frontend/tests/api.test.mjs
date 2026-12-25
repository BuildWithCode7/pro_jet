import test from "node:test";
import assert from "node:assert/strict";
import { api } from "../lib/api.ts";

test("checkout quotes come from the store API", async t => {
  const body = JSON.stringify({items: [{product_id: "p", quantity: 2}], coupon_code: "SAVE50"});
  const quote = {total_amount: 270, payment_methods: ["card", "cod"]};
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.ok(url.endsWith("/store/quote"));
    assert.equal(options.method, "POST");
    assert.equal(options.body, body);
    return Response.json(quote);
  });
  assert.deepEqual(await api.quote(body), quote);
});

test("a changed total rejects checkout without a receipt", async t => {
  t.mock.method(globalThis, "fetch", async () => Response.json({detail: "Total changed"}, {status: 409}));
  await assert.rejects(api.createOrder({expected_total: 45}), /Total changed/);
});

test("hosted checkout returns its redirect without treating the order as paid", async t => {
  const pending = {payment_status: "pending_payment", checkout_url: "https://checkout.stripe.com/test"};
  t.mock.method(globalThis, "fetch", async () => Response.json(pending));
  assert.deepEqual(await api.createOrder({payment_method: "card"}), pending);
});

import { inr, localisePrices } from "../lib/money.ts";

test("Indian storefront prices and agent budgets use the same rate", () => {
  assert.equal(inr(1500), "₹1,20,000");
  assert.equal(localisePrices("under ₹500"), "under ₹500");
  assert.equal(localisePrices("Total: $50.00"), "Total: ₹4,000");
  assert.equal(inr(6.99), "₹559.2");
});

import { shoppingTurn } from "../lib/money.ts";

test("product cards replace repeated listings and precede the question", () => {
  assert.deepEqual(shoppingTurn("Options:\n1. Product A\n\nYour budget?", 1),
    { text: "Options:", afterProducts: "Your budget?" });
  assert.deepEqual(shoppingTurn("No results.", 0), { text: "No results." });
});
