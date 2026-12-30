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

test("trial room sends jeans first and uses their result for the shirt", async t => {
  const { tryOn } = await import("../lib/tryOn.ts");
  const host = "https://fashn-ai-fashn-vton-1-5.hf.space";
  const image = new Blob(["photo"], {type: "image/jpeg"});
  globalThis.createImageBitmap = async () => ({width: 40, height: 70, close() {}});
  globalThis.document = {createElement: () => ({
    getContext: () => ({drawImage() {}}), toBlob: cb => cb(image)
  })};
  t.after(() => {delete globalThis.createImageBitmap; delete globalThis.document;});
  let uploads = 0;
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(options.credentials, "omit");
    if (url.startsWith("/products/")) return new Response(image);
    assert.equal(new URL(url).origin, host);
    if (url.endsWith("/upload")) return Response.json(["file" + ++uploads]);
    if (url.endsWith("/call/try_on")) {
      const {data} = JSON.parse(options.body);
      calls.push([data[0].path, data[1].path, data[2], data[3]]);
      return Response.json({event_id: "job"});
    }
    if (url.endsWith("/job")) return new Response(
      'event: heartbeat\ndata: null\n\nevent: complete\ndata: [{"url":"' + host + '/preview"}]\n\n');
    assert.equal(url, host + "/preview");
    return new Response(image);
  });
  const result = await tryOn(image, ["/products/jeans.jpg", "/products/shirt.jpg"],
    () => {}, new AbortController().signal);
  URL.revokeObjectURL(result);
  assert.deepEqual(calls, [["file1", "file2", "bottoms", "flat-lay"],
                           ["file3", "file4", "tops", "flat-lay"]]);
});
