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
  const { tryOn, PreviewCache } = await import("../lib/tryOn.ts");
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
      calls.push([data[0].path, data[1].path, data[2], data[3], data[4]]);
      return Response.json({event_id: "job"});
    }
    if (url.endsWith("/job")) return new Response(
      'event: heartbeat\ndata: null\n\nevent: complete\ndata: [{"url":"' + host + '/preview"}]\n\n');
    assert.equal(url, host + "/preview");
    return new Response(image);
  });
  const cache = new PreviewCache();
  async function preview(top, mode = "outfit", fast = true, photo = image) {
    const result = await tryOn(photo, ["/products/jeans.jpg", "/products/" + top + ".jpg"],
      () => {}, new AbortController().signal, cache, mode, fast, false);
    URL.revokeObjectURL(result);
  }
  await preview("shirt");
  assert.deepEqual(calls, [["file1", "file2", "bottoms", "flat-lay", 20],
                           ["file4", "file3", "tops", "flat-lay", 20]]);
  await preview("shirt");
  await preview("shirt", "bottoms");
  assert.equal(uploads, 4);
  assert.equal(calls.length, 2);
  await preview("hoodie");
  assert.equal(calls.length, 3);
  assert.equal(calls[2][2], "tops");
  await preview("shirt", "tops", false);
  assert.equal(calls.length, 4);
  assert.equal(calls[3][4], 50);
  await preview("shirt", "outfit", true, new Blob(["another photo"]));
  assert.equal(calls.length, 6);
  cache.clear();
  await preview("shirt");
  assert.equal(calls.length, 8);
});

test("preserve matched waist and wash when shopping from chat", async () => {
  const { cartVariant, trialRoomLink } = await import("../lib/api.ts");
  const item = {slug: "denim", subcategory: "Jeans & Bottoms",
    variants: [{name: "Waist", options: ["30W", "32W"]}, {name: "Wash", options: ["Indigo", "Blue"]}],
    matched_attributes: ["Size/Spec: 32W", "Color/Finish: Blue"]};
  assert.equal(cartVariant(item), "32W / Blue");
  assert.equal(trialRoomLink(item), "/fashion-studio?keep=denim&waist=32W");
});

test("Intel mode keeps both passes local even when the worker fails", async t => {
  const {tryOn} = await import("../lib/tryOn.ts");
  const image = new Blob(["photo"], {type:"image/jpeg"});
  globalThis.window = {location:{hostname:"localhost"}};
  globalThis.localStorage = {getItem: () => null};
  globalThis.createImageBitmap = async () => ({width:32,height:48,close(){}});
  globalThis.document = {createElement: () => ({
    getContext: () => ({drawImage(){}}),toBlob: cb => cb(image)
  })};
  t.after(() => { delete globalThis.window; delete globalThis.localStorage;
    delete globalThis.createImageBitmap; delete globalThis.document; });
  const calls = [];
  t.mock.method(globalThis,"fetch",async (url, opts) => {
    assert.ok(url.startsWith("/api/v1/store/try-on/local?"));
    calls.push(await opts.body.text());
    return calls.length === 3 ? Response.json({detail:"Not installed"},{status:503})
      : Response.json({image:btoa("intermediate")});
  });
  const run = () => tryOn(image, ["/products/jeans.jpg","/products/shirt.jpg"], () => {}, new AbortController().signal);
  URL.revokeObjectURL(await run());
  await assert.rejects(run(), /Not installed/);
  assert.deepEqual(calls, ["photo","intermediate","photo"]);
});
