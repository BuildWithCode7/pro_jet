"use client";
import { inr } from "@/lib/money";


import { FormEvent, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Star,
  Truck,
  ShieldCheck,
  RotateCcw,
  ShoppingCart,
  Zap,
  CheckCircle2,
  MapPin,
  Store,
  Heart,
  Tag,
  PackageCheck,
} from "lucide-react";
import { api, Product } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

export default function ProductDetailPage() {
  const params = useParams();
  const router = useRouter();
  const slug = String(params.slug);
  const { addToCart, toggleWishlist, isWishlisted, locationZip, setLocationZip } = useStore();

  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedOptions, setSelectedOptions] = useState<Record<string, string>>({});
  const [qty, setQty] = useState(1);
  const [pinInput, setPinInput] = useState(locationZip);
  const [pinChecked, setPinChecked] = useState<string | null>(null);

  // Review state
  const [revName, setRevName] = useState("");
  const [revRating, setRevRating] = useState(5);
  const [revTitle, setRevTitle] = useState("");
  const [revComment, setRevComment] = useState("");
  const [submittingReview, setSubmittingReview] = useState(false);

  useEffect(() => {
    loadProduct();
  }, [slug]);

  async function loadProduct() {
    setLoading(true);
    try {
      const data = await api.getProduct(slug);
      setProduct(data);
      const defaults: Record<string, string> = {};
      data.variants?.forEach((v) => {
        if (v.options?.length > 0) defaults[v.name] = v.options[0];
      });
      setSelectedOptions(defaults);
    } catch (err) {
      console.error("Failed to load product:", err);
    } finally {
      setLoading(false);
    }
  }

  const chosenVariantLabel =
    Object.values(selectedOptions).filter(Boolean).join(" / ") || "Standard";

  function handleAdd(openDrawer = false) {
    if (!product) return;
    addToCart(product, chosenVariantLabel, qty, openDrawer);
  }

  function handleBuyNow() {
    if (!product) return;
    addToCart(product, chosenVariantLabel, qty, false);
    router.push("/checkout");
  }

  function handlePinCheck(e: FormEvent) {
    e.preventDefault();
    if (!pinInput.trim() || !product) return;
    setLocationZip(pinInput.trim());
    setPinChecked(
      `Estimated delivery to ${pinInput.trim()} within ${
        product.delivery_days === 1 ? "24 hours" : `${product.delivery_days} business days`
      } (${product.cash_on_delivery ? "COD & Prepaid available" : "Prepaid only"}).`
    );
  }

  async function handleReviewSubmit(e: FormEvent) {
    e.preventDefault();
    if (!product) return;
    setSubmittingReview(true);
    try {
      await api.addProductReview(product.slug, {
        reviewer_name: revName,
        rating: revRating,
        title: revTitle,
        comment: revComment,
      });
      setRevName("");
      setRevTitle("");
      setRevComment("");
      setRevRating(5);
      await loadProduct();
    } catch (err: any) {
      alert(`Review failed: ${err.message}`);
    } finally {
      setSubmittingReview(false);
    }
  }

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12 text-center text-sm text-slate-500">
        Loading product details...
      </div>
    );
  }

  if (!product) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center space-y-3">
        <h1 className="text-xl font-bold text-slate-900">Product Not Found</h1>
        <Link href="/" className="text-sm font-semibold text-amber-700 hover:underline">
          Back to Storefront
        </Link>
      </div>
    );
  }

  const savings = Math.max(0, product.mrp - product.price);
  const inStock = product.stock_qty > 0;
  const saved = isWishlisted(product.id);
  const estEmi = inr(product.price / 6);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-8">
      {/* Breadcrumb */}
      <div className="flex items-center space-x-2 text-xs text-slate-500">
        <Link href="/" className="hover:text-slate-900 inline-flex items-center space-x-1">
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>ShopSphere Store</span>
        </Link>
        <span>/</span>
        <Link
          href={`/?category=${encodeURIComponent(product.category)}`}
          className="hover:text-slate-900"
        >
          {product.category}
        </Link>
        <span>/</span>
        <span className="text-slate-800 font-semibold truncate max-w-md">{product.title}</span>
      </div>

      {/* Main 3-Column Amazon/Flipkart PDP Layout */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 lg:p-8 grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Column 1: AI Studio White-Stage Product Gallery */}
        <div className="lg:col-span-4 space-y-4">
          <div className="aspect-square rounded-2xl overflow-hidden bg-white border border-slate-200 p-5 relative flex items-center justify-center group">
            <img
              src={product.image_url}
              alt={product.title}
              className="w-full h-full object-contain group-hover:scale-105 transition duration-300"
            />
            {product.badge && (
              <span className="absolute top-3 left-3 px-3 py-1 rounded bg-amber-400 text-slate-950 text-xs font-extrabold uppercase shadow-sm">
                {product.badge}
              </span>
            )}
            <button
              type="button"
              onClick={() => toggleWishlist(product)}
              className={`absolute top-3 right-3 w-9 h-9 rounded-full border flex items-center justify-center shadow-sm transition ${
                saved
                  ? "bg-rose-50 border-rose-200 text-rose-600"
                  : "bg-white border-slate-200 text-slate-500 hover:text-rose-500"
              }`}
              aria-label="Save to Wishlist"
            >
              <Heart className={`w-4 h-4 ${saved ? "fill-rose-500" : ""}`} />
            </button>
          </div>

          <div className="grid grid-cols-3 gap-2 pt-1 text-center text-[11px] text-slate-600">
            <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
              <RotateCcw className="w-4 h-4 text-emerald-600 mx-auto mb-1" />
              <span className="font-semibold block">{product.return_window_days}-Day Returns</span>
            </div>
            <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
              <ShieldCheck className="w-4 h-4 text-blue-600 mx-auto mb-1" />
              <span className="font-semibold block">
                {product.warranty_months > 0 ? `${product.warranty_months}M Warranty` : "Assured Quality"}
              </span>
            </div>
            <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-100">
              <Truck className="w-4 h-4 text-amber-600 mx-auto mb-1" />
              <span className="font-semibold block">
                {product.cash_on_delivery ? "Pay on Delivery" : "Fast Tracked"}
              </span>
            </div>
          </div>
        </div>

        {/* Column 2: Title, Rating, Stock, Price, Offers, Variants, Highlights */}
        <div className="lg:col-span-5 space-y-5">
          <div className="space-y-2 border-b border-slate-100 pb-4">
            <div className="flex items-center justify-between text-xs font-bold text-brand-600 uppercase tracking-wide">
              <span>{product.brand} Official Store</span>
              <span className="font-mono text-slate-500">SKU: {product.sku}</span>
            </div>
            <h1 className="text-xl sm:text-2xl font-extrabold text-slate-950 leading-snug">
              {product.title}
            </h1>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              {product.review_count ? <><span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded bg-emerald-700 text-white text-xs font-bold">
                <span>{product.rating.toFixed(1)}</span>
                <Star className="w-3.5 h-3.5 fill-white" />
              </span>
              <a href="#reviews" className="text-xs font-medium text-brand-600 hover:underline">
                {product.review_count.toLocaleString()} verified ratings
              </a></> : <span className="text-sm text-slate-500">New · No reviews yet</span>}
              <span
                className={`inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                  !inStock
                    ? "bg-red-100 text-red-700"
                    : product.stock_qty <= 15
                    ? "bg-orange-100 text-orange-800"
                    : "bg-emerald-50 text-emerald-700"
                }`}
              >
                <PackageCheck className="w-3.5 h-3.5" />
                <span>
                  {!inStock
                    ? "Out of Stock"
                    : `Current Stock: ${product.stock_qty} units available`}
                </span>
              </span>
            </div>
          </div>

          {/* Pricing Block */}
          <div className="space-y-1">
            <div className="flex items-baseline space-x-3">
              {product.discount_percent > 0 && (
                <span className="text-2xl font-light text-red-600">
                  -{product.discount_percent}%
                </span>
              )}
              <span className="text-3xl font-black text-slate-950">
                {inr(product.price)}
              </span>
            </div>
            {product.mrp > product.price && (
              <p className="text-xs text-slate-500">
                MRP: <span className="line-through">{inr(product.mrp)}</span> &bull;{" "}
                <span className="text-emerald-700 font-semibold">
                  Total Savings: {inr(savings)}
                </span>
              </p>
            )}
            <p className="text-xs text-slate-600">
              Illustrative EMI <strong>{estEmi}/mo</strong> (6 months)
            </p>
          </div>

          {/* Flipkart-Style Available Offers Card */}
          <div className="rounded-xl bg-amber-50/70 border border-amber-200 p-3.5 space-y-2 text-xs">
            <p className="font-extrabold text-slate-900 flex items-center space-x-1.5">
              <Tag className="w-3.5 h-3.5 text-amber-600" />
              <span>Available Bank &amp; Promo Offers</span>
            </p>
            <ul className="space-y-1 text-slate-700 text-[11px]">
              <li>
                &bull; <strong>WELCOME10:</strong> Get 10% instant discount at checkout on all categories
              </li>
              <li>
                &bull; <strong>SAVE50:</strong> Flat ₹4,000 off when cart subtotal is ₹24,000 or higher
              </li>
              <li>
                &bull; <strong>Free Express Shipping:</strong> Automatically unlocked on orders ₹4,000+
              </li>
            </ul>
          </div>

          {/* Interactive Variant Selector */}
          {product.variants && product.variants.length > 0 && (
            <div className="space-y-3 pt-1">
              {product.variants.map((variant) => (
                <div key={variant.name} className="space-y-1.5">
                  <p className="text-xs font-bold text-slate-700">
                    {variant.name}:{" "}
                    <span className="text-slate-950">{selectedOptions[variant.name]}</span>
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {variant.options.map((opt) => {
                      const active = selectedOptions[variant.name] === opt;
                      return (
                        <button
                          key={opt}
                          onClick={() =>
                            setSelectedOptions((prev) => ({ ...prev, [variant.name]: opt }))
                          }
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                            active
                              ? "border-amber-500 bg-amber-50 text-slate-950 ring-2 ring-amber-200"
                              : "border-slate-300 bg-white text-slate-700 hover:border-slate-500"
                          }`}
                        >
                          {opt}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Description & Key Highlights */}
          <div className="space-y-2.5 pt-2 border-t border-slate-100">
            <h2 className="text-sm font-bold text-slate-900">About this item</h2>
            <p className="text-xs text-slate-600 leading-relaxed">{product.description}</p>
            <ul className="space-y-1.5 pt-1">
              {product.highlights.map((h, i) => (
                <li key={i} className="flex items-start space-x-2 text-xs text-slate-700">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                  <span>{h}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Column 3: Amazon-Style Buy Box + Stock + Delivery Checker */}
        <div className="lg:col-span-3">
          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 space-y-4 sticky top-28">
            <div className="space-y-1">
              <p className="text-2xl font-black text-slate-950">{inr(product.price)}</p>
              <p className="text-xs text-emerald-700 font-semibold flex items-center space-x-1">
                <Truck className="w-3.5 h-3.5" />
                <span>
                  FREE Express Delivery (
                  {product.delivery_days === 1 ? "Tomorrow" : `${product.delivery_days} Days`})
                </span>
              </p>
            </div>

            {/* Delivery Pincode Check */}
            <form onSubmit={handlePinCheck} className="space-y-1.5">
              <label className="text-[11px] font-bold text-slate-600 flex items-center space-x-1">
                <MapPin className="w-3.5 h-3.5 text-amber-600" />
                <span>Check Delivery &amp; COD Availability</span>
              </label>
              <div className="flex space-x-1.5">
                <input
                  value={pinInput}
                  onChange={(e) => setPinInput(e.target.value)}
                  placeholder="PIN code" inputMode="numeric" required pattern="[1-9][0-9]{5}" maxLength={6} title="Enter a six-digit PIN code"
                  className="flex-1 px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
                />
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-[11px] font-bold"
                >
                  Check
                </button>
              </div>
              {pinChecked && <p className="text-[11px] text-emerald-700">{pinChecked}</p>}
            </form>

            {/* Stock Alert */}
            <div className="p-2.5 rounded-xl bg-white border border-slate-200 text-xs">
              {inStock ? (
                <div className="flex items-center justify-between">
                  <span
                    className={`font-bold ${
                      product.stock_qty <= 15 ? "text-orange-600" : "text-emerald-700"
                    }`}
                  >
                    {product.stock_qty <= 15
                      ? `Hurry! Only ${product.stock_qty} left`
                      : "In Stock — Ready to Ship"}
                  </span>
                  <span className="font-mono font-bold text-slate-700">{product.stock_qty} qty</span>
                </div>
              ) : (
                <span className="font-bold text-red-600">Currently Out of Stock</span>
              )}
            </div>

            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-700">Quantity:</span>
              <select
                value={qty}
                onChange={(e) => setQty(Number(e.target.value))}
                disabled={!inStock}
                className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-bold text-slate-900"
              >
                {Array.from({ length: Math.min(10, Math.max(1, product.stock_qty)) }, (_, i) => i + 1).map(
                  (num) => (
                    <option key={num} value={num}>
                      {num}
                    </option>
                  )
                )}
              </select>
            </div>

            <div className="space-y-2.5 pt-1">
              <button
                onClick={() => handleAdd(true)}
                disabled={!inStock}
                className="w-full py-2.5 rounded-full bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 disabled:text-slate-400 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1.5 shadow-sm transition"
              >
                <ShoppingCart className="w-4 h-4" />
                <span>Add to Cart</span>
              </button>

              <button
                onClick={handleBuyNow}
                disabled={!inStock}
                className="w-full py-2.5 rounded-full bg-orange-500 hover:bg-orange-600 disabled:bg-slate-200 disabled:text-slate-400 text-white font-bold text-xs flex items-center justify-center space-x-1.5 shadow-sm transition"
              >
                <Zap className="w-4 h-4" />
                <span>Buy Now</span>
              </button>
            </div>

            <div className="border-t border-slate-200 pt-3 space-y-1.5 text-[11px] text-slate-600">
              <div className="flex justify-between">
                <span className="text-slate-400">Ships from</span>
                <span className="font-medium text-slate-800">ShopSphere Express</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Sold by</span>
                <span className="font-medium text-slate-800 inline-flex items-center space-x-1">
                  <Store className="w-3 h-3 text-emerald-600" />
                  <span>{product.seller_name}</span>
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Warranty</span>
                <span className="font-medium text-slate-800">
                  {product.warranty_months > 0 ? `${product.warranty_months} Months Official` : "Standard"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Returns</span>
                <span className="font-medium text-slate-800">
                  {product.return_window_days}-day easy return
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Required Product Details & Specifications + Verified Reviews */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" id="reviews">
        <div className="lg:col-span-5 space-y-6">
          {/* Complete Required Product Details Card */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-base font-extrabold text-slate-900">Product Information &amp; Stock</h2>
            <div className="divide-y divide-slate-100 border border-slate-100 rounded-xl overflow-hidden text-xs">
              {[
                ["Product Name", product.title],
                ["Brand", product.brand],
                ["SKU / Model Code", product.sku],
                ["Category", `${product.category} / ${product.subcategory}`],
                ["Current Stock", `${product.stock_qty} units in warehouse`],
                ["Seller", product.seller_name],
                [
                  "Warranty",
                  product.warranty_months > 0
                    ? `${product.warranty_months} Months Manufacturer Warranty`
                    : "ShopSphere Quality Guarantee",
                ],
                ["Return Window", `${product.return_window_days} Days Replacement / Refund`],
                ["Payment Options", product.cash_on_delivery ? "Card, UPI, NetBanking, COD" : "Online Prepaid"],
              ].map(([k, v]) => (
                <div key={k} className="grid grid-cols-5 px-4 py-2.5 bg-white gap-2">
                  <span className="col-span-2 font-semibold text-slate-500">{k}</span>
                  <span className="col-span-3 text-slate-900 font-medium">{v}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Technical Specs Table */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-base font-extrabold text-slate-900">Technical Specifications</h2>
            <div className="divide-y divide-slate-100 border border-slate-100 rounded-xl overflow-hidden">
              {Object.entries(product.specs || {}).map(([k, v]) => (
                <div key={k} className="grid grid-cols-2 px-4 py-2.5 text-xs bg-white">
                  <span className="font-semibold text-slate-500">{k}</span>
                  <span className="text-slate-900 font-medium">{String(v)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Verified Reviews & Add Review */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6 h-fit">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-extrabold text-slate-900">Customer Reviews</h2>
              <p className="text-xs text-slate-500">
                {product.review_count ? "Average rating " + product.rating.toFixed(1) + " out of 5 (" + product.review_count + " total reviews)" : "Be the first to review this item."}
              </p>
            </div>
          </div>

          <div className="space-y-4">
            {product.reviews && product.reviews.length > 0 ? (
              product.reviews.map((r) => (
                <div key={r.id} className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <span className="inline-flex items-center space-x-0.5 px-1.5 py-0.5 rounded bg-emerald-700 text-white text-[10px] font-bold">
                        <span>{r.rating}</span>
                        <Star className="w-2.5 h-2.5 fill-white" />
                      </span>
                      <span className="text-xs font-bold text-slate-900">{r.title}</span>
                    </div>
                    {r.verified_purchase && (
                      <span className="text-[10px] font-semibold text-amber-700 bg-amber-50 px-2 py-0.5 rounded">
                        Verified Purchase
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">{r.comment}</p>
                  <p className="text-[11px] text-slate-400">
                    By {r.reviewer_name} &bull; {new Date(r.created_at).toLocaleDateString()}
                  </p>
                </div>
              ))
            ) : (
              <p className="text-xs text-slate-500">No written reviews yet. Be the first to review!</p>
            )}
          </div>

          <form onSubmit={handleReviewSubmit} className="border-t border-slate-100 pt-5 space-y-3">
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-600">
              Write a Customer Review
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                required
                value={revName}
                onChange={(e) => setRevName(e.target.value)}
                placeholder="Your Name"
                className="px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
              />
              <select
                value={revRating}
                onChange={(e) => setRevRating(Number(e.target.value))}
                className="px-3 py-2 text-xs border border-slate-300 rounded-lg bg-white outline-none focus:ring-2 focus:ring-amber-400"
              >
                <option value={5}>5 Stars — Excellent</option>
                <option value={4}>4 Stars — Good</option>
                <option value={3}>3 Stars — Average</option>
                <option value={2}>2 Stars — Subpar</option>
                <option value={1}>1 Star — Poor</option>
              </select>
            </div>
            <input
              type="text"
              required
              value={revTitle}
              onChange={(e) => setRevTitle(e.target.value)}
              placeholder="Review headline"
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
            />
            <textarea
              required
              rows={2}
              value={revComment}
              onChange={(e) => setRevComment(e.target.value)}
              placeholder="Share what you liked or disliked..."
              className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg outline-none focus:ring-2 focus:ring-amber-400"
            />
            <button
              type="submit"
              disabled={submittingReview}
              className="px-5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold transition"
            >
              {submittingReview ? "Posting..." : "Submit Review"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
