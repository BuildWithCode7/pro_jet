"use client";
import { inr } from "@/lib/money";


import Link from "next/link";
import { Star, ShoppingCart, Truck, ShieldCheck, Heart, PackageCheck } from "lucide-react";
import type { Product } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

export default function ProductCard({ product }: { product: Product }) {
  const { addToCart, toggleWishlist, isWishlisted } = useStore();
  const saved = isWishlisted(product.id);
  const inStock = product.stock_qty > 0;
  const lowStock = product.stock_qty > 0 && product.stock_qty <= 15;

  return (
    <div className="group bg-white rounded-xl border border-slate-200 hover:border-amber-400 shadow-sm hover:shadow-md transition flex flex-col overflow-hidden">
      {/* Studio White Product Photo Stage */}
      <div className="relative aspect-[5/4] bg-white border-b border-slate-100 p-3 overflow-hidden">
        <Link href={`/products/${product.slug}`} className="w-full h-full block">
          <img
            loading="lazy" src={product.image_url}
            alt={product.title}
            className="w-full h-full object-contain group-hover:scale-[1.04] transition duration-300"
          />
        </Link>

        {product.badge && (
          <span
            className={`absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded text-[10px] font-extrabold uppercase tracking-wide shadow-sm ${
              product.badge === "ShopSphere Choice"
                ? "bg-slate-900 text-amber-400"
                : product.badge === "Top Deal"
                ? "bg-red-600 text-white"
                : "bg-amber-400 text-slate-950"
            }`}
          >
            {product.badge}
          </span>
        )}

        <div className="absolute top-2.5 right-2.5 flex items-center space-x-1.5">
          {product.discount_percent > 0 && (
            <span className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[10px] font-extrabold shadow-sm">
              {product.discount_percent}% OFF
            </span>
          )}
          <button
            type="button"
            onClick={() => toggleWishlist(product)}
            className={`w-7 h-7 rounded-full border flex items-center justify-center shadow-sm transition ${
              saved
                ? "bg-rose-50 border-rose-200 text-rose-600"
                : "bg-white/95 border-slate-200 text-slate-400 hover:text-rose-500"
            }`}
            aria-label="Toggle Wishlist"
          >
            <Heart className={`w-3.5 h-3.5 ${saved ? "fill-rose-500" : ""}`} />
          </button>
        </div>
      </div>

      {/* Card Body */}
      <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] text-slate-500 font-semibold uppercase tracking-wide">
            <span>{product.brand} &bull; {product.subcategory}</span>
            <span className="font-mono text-[10px] text-slate-400">{product.sku}</span>
          </div>

          <Link
            href={`/products/${product.slug}`}
            className="text-sm font-semibold text-slate-900 hover:text-amber-700 line-clamp-2 leading-snug block"
          >
            {product.title}
          </Link>

          {/* Rating + Live Stock Pill */}
          <div className="flex items-center justify-between gap-2 pt-0.5">
            {!product.review_count ? <span className="text-xs font-semibold text-blue-700">New · No reviews yet</span> : <div className="flex items-center space-x-1.5">
              <span className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-emerald-700 text-white text-[11px] font-bold">
                <span>{product.rating.toFixed(1)}</span>
                <Star className="w-3 h-3 fill-white" />
              </span>
              <span className="text-xs text-slate-500">({product.review_count.toLocaleString()})</span>
            </div>}

            <span
              className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                !inStock
                  ? "bg-red-100 text-red-700"
                  : lowStock
                  ? "bg-orange-100 text-orange-800"
                  : "bg-emerald-50 text-emerald-700"
              }`}
            >
              <PackageCheck className="w-3 h-3" />
              <span>
                {!inStock
                  ? "Out of Stock"
                  : lowStock
                  ? `Only ${product.stock_qty} left`
                  : `In Stock: ${product.stock_qty}`}
              </span>
            </span>
          </div>
        </div>

        {/* Pricing + Key Specs Strip + Cart Action */}
        <div className="space-y-2.5 pt-2 border-t border-slate-100">
          <div className="flex items-baseline justify-between">
            <div className="flex items-baseline space-x-2">
              <span className="text-lg font-extrabold text-slate-950">
                {inr(product.price)}
              </span>
              {product.mrp > product.price && (
                <span className="text-xs text-slate-400 line-through">
                  {inr(product.mrp)}
                </span>
              )}
            </div>
            {product.cash_on_delivery && (
              <span className="text-[10px] font-semibold text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded">
                COD Ready
              </span>
            )}
          </div>

          <div className="flex items-center justify-between text-[11px] text-slate-600">
            <span className="inline-flex items-center space-x-1 text-emerald-700 font-medium">
              <Truck className="w-3.5 h-3.5" />
              <span>
                FREE {product.delivery_days === 1 ? "Next-Day" : `${product.delivery_days}-Day`}
              </span>
            </span>
            <span className="inline-flex items-center space-x-1 text-slate-500">
              <ShieldCheck className="w-3.5 h-3.5 text-brand-600" />
              <span>
                {product.warranty_months > 0
                  ? `${product.warranty_months}M Warranty`
                  : `${product.return_window_days}d Return`}
              </span>
            </span>
          </div>

          <button
            onClick={() => addToCart(product, undefined, 1, false)}
            disabled={!inStock}
            className="w-full py-2 rounded-lg bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 disabled:text-slate-400 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1.5 shadow-sm transition"
          >
            <ShoppingCart className="w-3.5 h-3.5" />
            <span>{inStock ? "Add to Cart" : "Currently Unavailable"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
