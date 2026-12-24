"use client";
import { inr } from "@/lib/money";


import Link from "next/link";
import { X, ShoppingBag, Plus, Minus, Trash2, Truck, ArrowRight, ShieldCheck } from "lucide-react";
import { useStore } from "@/components/StoreContext";

export default function CartDrawer() {
  const {
    cart,
    cartOpen,
    setCartOpen,
    updateQty,
    removeItem,
    itemCount,
    subtotal,
    totalSavings,
  } = useStore();

  if (!cartOpen) return null;

  const freeShippingThreshold = 50;
  const remainingForFreeShip = Math.max(0, freeShippingThreshold - subtotal);
  const progressPct = Math.min(100, Math.round((subtotal / freeShippingThreshold) * 100));

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-950/50 backdrop-blur-[1px]"
        onClick={() => setCartOpen(false)}
      />

      {/* Drawer Panel */}
      <aside className="relative w-full max-w-md bg-white h-full shadow-2xl flex flex-col z-10 border-l border-slate-200">
        <div className="px-5 py-4 bg-slate-900 text-white flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <ShoppingBag className="w-5 h-5 text-amber-400" />
            <div>
              <h2 className="text-sm font-bold">Shopping Cart</h2>
              <p className="text-[11px] text-slate-300">
                {itemCount} {itemCount === 1 ? "item" : "items"} selected
              </p>
            </div>
          </div>
          <button
            onClick={() => setCartOpen(false)}
            className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-300 hover:text-white transition"
            aria-label="Close Cart"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Free Shipping Meter */}
        <div className="px-5 py-3 bg-emerald-50 border-b border-emerald-100">
          <div className="flex items-center space-x-2 text-xs font-medium text-emerald-900">
            <Truck className="w-4 h-4 text-emerald-600 shrink-0" />
            {remainingForFreeShip === 0 ? (
              <span>Your order qualifies for <strong>FREE Express Delivery!</strong></span>
            ) : (
              <span>
                Add <strong>{inr(remainingForFreeShip)}</strong> more for FREE Express Shipping
              </span>
            )}
          </div>
          <div className="mt-2 h-1.5 w-full bg-emerald-200 rounded-full overflow-hidden">
            <div
              className="h-full bg-emerald-600 transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>

        {/* Items List */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {cart.length === 0 ? (
            <div className="text-center py-16">
              <ShoppingBag className="w-12 h-12 text-slate-300 mx-auto mb-3" />
              <p className="text-sm font-semibold text-slate-800">Your ShopSphere Cart is empty</p>
              <p className="text-xs text-slate-500 mt-1 mb-5">
                Explore today&apos;s lightning deals across electronics, fashion, and home essentials.
              </p>
              <button
                onClick={() => setCartOpen(false)}
                className="px-5 py-2.5 rounded-lg bg-amber-400 hover:bg-amber-500 text-slate-900 font-bold text-xs shadow-sm transition"
              >
                Continue Shopping
              </button>
            </div>
          ) : (
            cart.map((item) => (
              <div
                key={item.key}
                className="flex space-x-3.5 pb-4 border-b border-slate-100 last:border-b-0"
              >
                <Link
                  href={`/products/${item.slug}`}
                  onClick={() => setCartOpen(false)}
                  className="w-20 h-20 rounded-lg bg-white p-1.5 border border-slate-200 overflow-hidden shrink-0"
                >
                  <img
                    src={item.image_url}
                    alt={item.title}
                    className="w-full h-full object-contain"
                  />
                </Link>

                <div className="flex-1 min-w-0">
                  <Link
                    href={`/products/${item.slug}`}
                    onClick={() => setCartOpen(false)}
                    className="text-xs font-semibold text-slate-900 line-clamp-2 hover:text-amber-700"
                  >
                    {item.title}
                  </Link>
                  <p className="text-[11px] text-slate-500 mt-0.5">{item.selected_variant}</p>

                  <div className="flex items-baseline space-x-2 mt-1.5">
                    <span className="text-sm font-bold text-slate-900">
                      {inr((item.price * item.quantity))}
                    </span>
                    {item.mrp > item.price && (
                      <span className="text-[11px] text-slate-400 line-through">
                        {inr((item.mrp * item.quantity))}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center justify-between mt-2.5">
                    <div className="inline-flex items-center border border-slate-300 rounded-lg bg-slate-50">
                      <button
                        onClick={() => updateQty(item.key, item.quantity - 1)}
                        className="p-1.5 text-slate-700 hover:bg-slate-200 rounded-l-lg"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="w-3 h-3" />
                      </button>
                      <span className="px-2.5 text-xs font-bold text-slate-900">{item.quantity}</span>
                      <button
                        onClick={() => updateQty(item.key, item.quantity + 1)}
                        className="p-1.5 text-slate-700 hover:bg-slate-200 rounded-r-lg"
                        aria-label="Increase quantity"
                      >
                        <Plus className="w-3 h-3" />
                      </button>
                    </div>

                    <button
                      onClick={() => removeItem(item.key)}
                      className="text-xs text-slate-400 hover:text-red-600 inline-flex items-center space-x-1 transition"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      <span>Remove</span>
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Footer Totals & Checkout CTA */}
        {cart.length > 0 && (
          <div className="p-5 border-t border-slate-200 bg-slate-50 space-y-3">
            <div className="space-y-1 text-xs">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal ({itemCount} items)</span>
                <span className="font-semibold text-slate-900">{inr(subtotal)}</span>
              </div>
              {totalSavings > 0 && (
                <div className="flex justify-between text-emerald-700 font-medium">
                  <span>Instant Deal Savings</span>
                  <span>-{inr(totalSavings)}</span>
                </div>
              )}
            </div>

            <Link
              href="/checkout"
              onClick={() => setCartOpen(false)}
              className="w-full py-3 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold text-sm shadow-sm flex items-center justify-center space-x-2 transition"
            >
              <span>Proceed to Checkout</span>
              <ArrowRight className="w-4 h-4" />
            </Link>

            <div className="flex items-center justify-center space-x-1.5 text-[11px] text-slate-500">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
              <span>ShopSphere Buyer Protection &amp; Easy Returns</span>
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
