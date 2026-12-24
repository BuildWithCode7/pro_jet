"use client";
import { inr } from "@/lib/money";


import { FormEvent, useState, useEffect } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  CreditCard,
  Lock,
  MapPin,
  PackageCheck,
  ShieldCheck,
  Tag,
  Truck,
  ArrowRight,
  ShoppingBag,
} from "lucide-react";
import { api, Order, Quote } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

export default function CheckoutPage() {
  const { cart, locationZip, totalSavings, clearCart, updateQty, removeItem } = useStore();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [line1, setLine1] = useState("");
  const [city, setCity] = useState("");
  const [stateCode, setStateCode] = useState("");
  const [postalCode, setPostalCode] = useState("");
  useEffect(() => setPostalCode(locationZip), [locationZip]);

  const [paymentMethod, setPaymentMethod] = useState<"card" | "upi" | "netbanking" | "cod">("card");
  const [couponInput, setCouponInput] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState<string | null>(null);
  const [couponError, setCouponError] = useState<string | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmedOrder, setConfirmedOrder] = useState<Order | null>(null);

  const [result, setResult] = useState<{key: string; quote: Quote} | null>(null);
  const key = JSON.stringify({
    items: cart.map(({product_id, quantity, selected_variant}) => ({product_id, quantity, selected_variant})),
    coupon_code: appliedCoupon,
  });
  const quote = result?.key === key ? result.quote : null;
  useEffect(() => {
    let active = true;
    setResult(null);
    if (!cart.length) return;
    api.quote(key).then(value => {
      if (active) setResult({key, quote: value});
    }).catch(err => {
      if (!active) return;
      setCouponError(err.message);
      if (appliedCoupon) setAppliedCoupon(null);
    });
    return () => { active = false; };
  }, [key, cart.length, appliedCoupon]);

  const subtotal = quote?.subtotal ?? 0;
  const promoDiscount = quote?.discount_amount ?? 0;
  const shippingFee = quote?.shipping_fee ?? 0;
  const tax = quote?.tax_amount ?? 0;
  const grandTotal = quote?.total_amount ?? 0;

  function handleApplyCoupon() {
    setCouponError(null);
    setAppliedCoupon(couponInput.trim().toUpperCase() || null);
  }

  async function handlePlaceOrder(e: FormEvent) {
    e.preventDefault();
    if (!quote || submitting) return;
    if (cart.length === 0) return;
    setError(null);
    setSubmitting(true);
    try {
      const order = await api.createOrder({
        expected_total: grandTotal,
        customer_name: fullName,
        customer_email: email,
        customer_phone: phone,
        shipping_address: {
          full_name: fullName,
          phone,
          line1,
          city,
          state: stateCode,
          postal_code: postalCode,
          country: "India",
        },
        payment_method: paymentMethod,
        coupon_code: appliedCoupon || undefined,
        items: cart.map((i) => ({
          product_id: i.product_id,
          quantity: i.quantity,
          selected_variant: i.selected_variant,
        })),
      });
      if (order.checkout_url) {
        clearCart();
        window.location.assign(order.checkout_url);
        return;
      }
      setConfirmedOrder(order);
      clearCart();
    } catch (err: any) {
      setError(err.message || "Checkout failed. Please check fields and stock.");
    } finally {
      setSubmitting(false);
    }
  }

  // Confirmed Receipt State
  if (confirmedOrder) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-10">
        <div className="bg-white rounded-2xl border border-emerald-200 shadow-lg p-8 space-y-6">
          <div className="flex items-center space-x-3 pb-5 border-b border-slate-100">
            <div className="w-12 h-12 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0">
              <PackageCheck className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-black text-slate-950">Order Confirmed!</h1>
              <p className="text-xs text-slate-600 mt-0.5">
                Thank you, <strong>{confirmedOrder.customer_name}</strong>. Your confirmation receipt has been recorded.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 bg-slate-50 rounded-xl p-4 border border-slate-200 text-xs">
            <div>
              <span className="text-slate-500 block">Order Number</span>
              <span className="font-mono font-extrabold text-slate-900">{confirmedOrder.order_number}</span>
            </div>
            <div>
              <span className="text-slate-500 block">Tracking Number</span>
              <span className="font-mono font-bold text-slate-800">{confirmedOrder.tracking_number}</span>
            </div>
            <div>
              <span className="text-slate-500 block">Estimated Delivery</span>
              <span className="font-bold text-emerald-700">{confirmedOrder.estimated_delivery}</span>
            </div>
          </div>

          <div className="space-y-2">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Items Ordered</h2>
            <div className="divide-y divide-slate-100 border border-slate-100 rounded-xl">
              {confirmedOrder.items.map((item) => (
                <div key={item.id} className="flex items-center justify-between p-3 text-xs">
                  <div className="flex items-center space-x-3">
                    <img src={item.image_url} alt={item.product_title} className="w-12 h-12 rounded-lg object-contain bg-white border border-slate-200 p-1" />
                    <div>
                      <p className="font-semibold text-slate-900">{item.product_title}</p>
                      <p className="text-slate-500">
                        {item.selected_variant} &bull; Qty {item.quantity}
                      </p>
                    </div>
                  </div>
                  <span className="font-bold text-slate-900">{inr(item.line_total)}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-between items-center pt-4 border-t border-slate-100">
            <div>
              <p className="text-xs text-slate-500">Total Paid ({confirmedOrder.payment_method.toUpperCase()})</p>
              <p className="text-2xl font-black text-slate-950">{inr(confirmedOrder.total_amount)}</p>
            </div>
            <div className="flex space-x-3">
              <Link
                href="/"
                className="px-4 py-2.5 rounded-xl border border-slate-300 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Continue Shopping
              </Link>
              <Link
                href="/orders"
                className="px-5 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 text-xs font-extrabold flex items-center space-x-1.5 shadow-sm"
              >
                <span>Track Live Order</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (cart.length === 0) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center space-y-4">
        <ShoppingBag className="w-14 h-14 text-slate-300 mx-auto" />
        <h1 className="text-xl font-bold text-slate-900">Your cart is currently empty</h1>
        <p className="text-xs text-slate-500">Add items from ShopSphere before checking out.</p>
        <Link
          href="/"
          className="inline-block px-6 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold text-xs"
        >
          Browse Marketplace Deals
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-black text-slate-950 flex items-center space-x-2">
            <Lock className="w-5 h-5 text-emerald-600" />
            <span>Secure Checkout</span>
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Fast verified fulfillment &amp; ShopSphere Buyer Protection on every item.
          </p>
        </div>
      </div>

      <form onSubmit={handlePlaceOrder} className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: Shipping + Payment + Item Review */}
        <div className="lg:col-span-8 space-y-6">
          {/* 1. Delivery Address */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-sm font-extrabold text-slate-900 flex items-center space-x-2">
              <MapPin className="w-4 h-4 text-amber-600" />
              <span>1. Shipping Address</span>
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Full Name</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Email (for order updates)</label>
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">Mobile number (+91)</label>
                <input
                  required
                  inputMode="tel" pattern="(?:[+]91[ ]?)?[6-9][0-9]{9}" title="Enter a 10-digit Indian mobile number" value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">Street Address</label>
              <input
                required
                value={line1}
                onChange={(e) => setLine1(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">City</label>
                <input
                  required
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">State</label>
                <input
                  required
                  value={stateCode}
                  onChange={(e) => setStateCode(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">PIN code</label>
                <input
                  required
                  inputMode="numeric" pattern="[1-9][0-9]{5}" maxLength={6} title="Enter a six-digit PIN code" value={postalCode}
                  onChange={(e) => setPostalCode(e.target.value)}
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
              </div>
            </div>
          </div>

          {/* 2. Payment Method */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-sm font-extrabold text-slate-900 flex items-center space-x-2">
              <CreditCard className="w-4 h-4 text-amber-600" />
              <span>2. Payment Method</span>
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { id: "card", label: "Credit / Debit Card" },
                { id: "upi", label: "Instant UPI Pay" },
                { id: "netbanking", label: "Net Banking" },
                { id: "cod", label: "Cash on Delivery" },
              ].filter(m => quote?.payment_methods.includes(m.id)).map((m) => (
                <button
                  type="button"
                  key={m.id}
                  onClick={() => setPaymentMethod(m.id as any)}
                  className={`p-3 rounded-xl border text-left text-xs font-bold transition ${
                    paymentMethod === m.id
                      ? "border-amber-500 bg-amber-50 text-slate-950 ring-2 ring-amber-200"
                      : "border-slate-200 text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          {/* 3. Review Items */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-sm font-extrabold text-slate-900 flex items-center space-x-2">
              <Truck className="w-4 h-4 text-emerald-600" />
              <span>3. Review Items &amp; Delivery ({cart.length})</span>
            </h2>
            <div className="divide-y divide-slate-100">
              {cart.map((item) => (
                <div key={item.key} className="py-3 flex items-center justify-between gap-4 text-xs">
                  <div className="flex items-center space-x-3">
                    <img src={item.image_url} alt={item.title} className="w-14 h-14 rounded-lg object-contain bg-white border border-slate-200 p-1" />
                    <div>
                      <p className="font-bold text-slate-900 line-clamp-1">{item.title}</p>
                      <p className="text-slate-500">
                        {item.selected_variant} &bull; Free {item.delivery_days}-day delivery
                      </p>
                      <div className="flex items-center space-x-2 mt-1">
                        <button
                          type="button"
                          onClick={() => updateQty(item.key, item.quantity - 1)}
                          className="px-2 py-0.5 border border-slate-300 rounded font-bold"
                        >
                          -
                        </button>
                        <span className="font-bold">{item.quantity}</span>
                        <button
                          type="button"
                          onClick={() => updateQty(item.key, item.quantity + 1)}
                          className="px-2 py-0.5 border border-slate-300 rounded font-bold"
                        >
                          +
                        </button>
                        <button
                          type="button"
                          onClick={() => removeItem(item.key)}
                          className="text-red-600 hover:underline ml-2"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  </div>
                  <span className="font-extrabold text-sm text-slate-950">
                    {inr((item.price * item.quantity))}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right: Summary Box + Promo */}
        <div className="lg:col-span-4 space-y-4 sticky top-28">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-sm font-extrabold text-slate-900">Order Summary</h2>

            {/* Promo Code Box */}
            <div className="space-y-1.5">
              <div className="flex space-x-2">
                <div className="relative flex-1">
                  <Tag className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                  <input
                    type="text"
                    value={couponInput}
                    onChange={(e) => setCouponInput(e.target.value)}
                    placeholder="Promo code (e.g., WELCOME10)"
                    className="w-full pl-8 pr-2.5 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400 uppercase"
                  />
                </div>
                <button
                  type="button"
                  onClick={handleApplyCoupon}
                  className="px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-bold hover:bg-slate-800"
                >
                  Apply
                </button>
              </div>
              {appliedCoupon && (
                <p className="text-[11px] font-semibold text-emerald-700 flex items-center space-x-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Coupon {appliedCoupon} applied!</span>
                </p>
              )}
              {quote?.demo && <p className="text-xs">Demo checkout. No payment will be collected.</p>}
              {couponError && <p className="text-[11px] text-red-600">{couponError}</p>}
            </div>

            <div className="space-y-2 pt-3 border-t border-slate-100 text-xs">
              <div className="flex justify-between text-slate-600">
                <span>Items Subtotal</span>
                <span>{inr(subtotal)}</span>
              </div>
              {totalSavings > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Catalog Discount Savings</span>
                  <span>-{inr(totalSavings)}</span>
                </div>
              )}
              {promoDiscount > 0 && (
                <div className="flex justify-between text-emerald-700 font-bold">
                  <span>Promo ({appliedCoupon})</span>
                  <span>-{inr(promoDiscount)}</span>
                </div>
              )}
              <div className="flex justify-between text-slate-600">
                <span>Express Shipping</span>
                <span className={shippingFee === 0 ? "text-emerald-700 font-bold" : ""}>
                  {shippingFee === 0 ? "FREE" : inr(shippingFee)}
                </span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Estimated Tax (8%)</span>
                <span>{inr(tax)}</span>
              </div>
              <div className="flex justify-between text-base font-black text-slate-950 pt-3 border-t border-slate-200">
                <span>Order Total</span>
                <span>{inr(grandTotal)}</span>
              </div>
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
                {error}
              </div>
            )}

            <p className="text-xs text-slate-600">Prices shown at a fixed demo rate of ₹80 per US dollar. {quote && !quote.demo && paymentMethod === "card" && <strong>Card charge in USD: {grandTotal.toFixed(2)}.</strong>}</p>
            <button
              type="submit"
              disabled={submitting || !quote}
              className="w-full py-3.5 rounded-xl bg-amber-400 hover:bg-amber-500 disabled:opacity-50 text-slate-950 font-black text-sm shadow-md transition"
            >
              {submitting ? "Placing Order..." : `Place Order (${inr(grandTotal)})`}
            </button>

            <div className="flex items-center justify-center space-x-1.5 text-[11px] text-slate-500">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              <span>Encrypted Checkout &bull; Verified Inventory</span>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
