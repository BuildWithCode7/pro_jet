"use client";
import { inr } from "@/lib/money";


import Link from "next/link";
import { PackageCheck, ShieldCheck, ShoppingCart, Truck } from "lucide-react";
import { Product, SearchMatchProduct } from "@/lib/api";

interface Props {
  item: SearchMatchProduct;
  onAddToCart: (product: Product) => void;
}

const STATUS_BADGES: Record<string, { label: string; className: string }> = {
  available: { label: "Exact Match", className: "bg-emerald-600 text-white" },
  partial_match: { label: "Alternative Variant", className: "bg-amber-400 text-slate-950" },
  out_of_stock: { label: "Out of Stock", className: "bg-red-600 text-white" },
};

export function SearchMatchCard({ item, onAddToCart }: Props) {
  const badge = STATUS_BADGES[item.availability_status] || STATUS_BADGES.out_of_stock;
  const inStock = item.stock_qty > 0;

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col justify-between">
      <div>
        <Link
          href={`/products/${item.slug}`}
          className="block aspect-[5/4] bg-white border-b border-slate-100 p-4 relative"
        >
          <img src={item.image_url} alt={item.title} className="w-full h-full object-contain" />
          <span className={`absolute top-3 left-3 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase ${badge.className}`}>
            {badge.label}
          </span>
        </Link>

        <div className="p-4 space-y-3">
          <div>
            <p className="text-[11px] font-bold uppercase text-slate-500">
              {item.brand} &bull; {item.sku}
            </p>
            <Link
              href={`/products/${item.slug}`}
              className="text-sm font-bold text-slate-900 hover:text-amber-700 line-clamp-2 mt-0.5 block"
            >
              {item.title}
            </Link>
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-baseline space-x-2">
              <span className="text-lg font-black text-slate-950">{inr(item.price)}</span>
              {item.mrp > item.price && (
                <span className="text-xs text-slate-400 line-through">{inr(item.mrp)}</span>
              )}
            </div>
            <span
              className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[11px] font-bold ${
                inStock ? "bg-emerald-50 text-emerald-700" : "bg-red-100 text-red-700"
              }`}
            >
              <PackageCheck className="w-3.5 h-3.5" />
              <span>{inStock ? `${item.stock_qty} units in stock` : "0 in stock"}</span>
            </span>
          </div>

          <p className="text-xs text-slate-600">{item.availability_reason}</p>

          <div className="flex flex-wrap gap-1.5">
            {item.matched_attributes.map((attr) => (
              <span
                key={attr}
                className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 text-[10px] font-semibold"
              >
                ✓ {attr}
              </span>
            ))}
            {item.missing_attributes.map((miss) => (
              <span
                key={miss}
                className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold"
              >
                ! Differs: {miss}
              </span>
            ))}
          </div>

          {item.variants && item.variants.length > 0 && (
            <div className="text-[11px] text-slate-600 bg-slate-50 p-2 rounded-lg border border-slate-100 space-y-1">
              {item.variants.map((variant) => (
                <div key={variant.name}>
                  <strong>{variant.name}:</strong> {(variant.options || []).join(", ")}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="p-4 pt-0 space-y-2">
        <div className="flex items-center justify-between text-[11px] text-slate-500">
          <span className="inline-flex items-center space-x-1">
            <Truck className="w-3.5 h-3.5 text-emerald-600" />
            <span>{item.delivery_days}-Day Delivery</span>
          </span>
          <span className="inline-flex items-center space-x-1">
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600" />
            <span>{item.return_window_days}-Day Returns</span>
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <Link
            href={`/products/${item.slug}`}
            className="py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-800 font-bold text-xs text-center transition"
          >
            Full Details
          </Link>
          <button
            type="button"
            disabled={!inStock}
            onClick={() => onAddToCart(item)}
            className="py-2 rounded-lg bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1 transition"
          >
            <ShoppingCart className="w-3.5 h-3.5" />
            <span>Add to Cart</span>
          </button>
        </div>
      </div>
    </div>
  );
}
