"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
  Star,
  Tag,
  Truck,
  ShieldCheck,
  RotateCcw,
  Sparkles,
  X,
  Zap,
  Heart,
  PackageCheck,
} from "lucide-react";
import { api, Product, StoreMeta } from "@/lib/api";
import ProductCard from "@/components/ProductCard";
import { useStore } from "@/components/StoreContext";

const HERO_SLIDES = [
  {
    badge: "MEGA SAVINGS FESTIVAL",
    title: "Studio Audio, 4K OLED & Flagship Tech",
    subtitle:
      "Save up to 38% on top-rated headphones, OLED monitors, and 5G smartphones with live inventory & FREE next-day delivery over $50.",
    ctaLabel: "Shop Electronics",
    href: "/?category=Electronics",
    gradient: "from-slate-950 via-indigo-950 to-slate-900",
    accent: "text-amber-400",
    featuredImage: "/products/sonicpulse-anc-headphones.jpg",
  },
  {
    badge: "HEALTH & MEDICAL ESSENTIALS",
    title: "Clinical Monitors, Oximeters & First Aid",
    subtitle:
      "Shop FDA-cleared blood pressure monitors, contactless thermometers, OLED pulse oximeters & sterile emergency trauma kits.",
    ctaLabel: "Shop Health & Medical",
    href: "/?category=Health%20%26%20Medical",
    gradient: "from-slate-950 via-cyan-950 to-slate-900",
    accent: "text-cyan-400",
    featuredImage: "/products/medcare-bp-monitor-pro.jpg",
  },
  {
    badge: "SPORTS NUTRITION & FITNESS",
    title: "Whey Isolate, Creatine & Pre-Workout",
    subtitle:
      "Fuel recovery with lab-tested grass-fed whey isolate, pure micronized creatine, pre-workout combos & daily Omega-3 multis.",
    ctaLabel: "Shop Supplements",
    href: "/?category=Workout%20Supplements",
    gradient: "from-zinc-950 via-rose-950 to-slate-950",
    accent: "text-rose-400",
    featuredImage: "/products/purewhey-isolate-chocolate-2kg.jpg",
  },
  {
    badge: "ALL-SEASON FASHION & CLOTHING",
    title: "Oxford Shirts, Stretch Denim & Outerwear",
    subtitle:
      "Upgrade your wardrobe with 420GSM hoodies, selvedge stretch denim, packable puffer jackets & performance training tees.",
    ctaLabel: "Shop Clothing",
    href: "/?category=Fashion%20%26%20Apparel",
    gradient: "from-slate-900 via-emerald-950 to-slate-950",
    accent: "text-emerald-400",
    featuredImage: "/products/alpineguard-lightweight-puffer-jacket.jpg",
  },
];

const CATEGORY_CARDS = [
  {
    name: "Electronics",
    tagline: "Headphones, 4K OLED & Keyboards",
    image: "/products/sonicpulse-anc-headphones.jpg",
  },
  {
    name: "Mobiles & Laptops",
    tagline: "5G Phones, Laptops & Watches",
    image: "/products/zenbook-air-14-laptop.jpg",
  },
  {
    name: "Fashion & Apparel",
    tagline: "Shirts, Jeans, Jackets & Shoes",
    image: "/products/alpineguard-lightweight-puffer-jacket.jpg",
  },
  {
    name: "Health & Medical",
    tagline: "BP Monitors, Oximeters & Kits",
    image: "/products/medcare-bp-monitor-pro.jpg",
  },
  {
    name: "Workout Supplements",
    tagline: "Whey Isolate, Creatine & Pre",
    image: "/products/purewhey-isolate-chocolate-2kg.jpg",
  },
  {
    name: "Home & Kitchen",
    tagline: "20-Bar Espresso & Smart HEPA",
    image: "/products/baristapro-espresso-maker.jpg",
  },
];

const PRICE_PRESETS = [
  { key: "all", label: "All Prices", min: undefined, max: undefined },
  { key: "u75", label: "Under $75", min: 0, max: 75 },
  { key: "75_200", label: "$75 – $200", min: 75, max: 200 },
  { key: "200_500", label: "$200 – $500", min: 200, max: 500 },
  { key: "500p", label: "$500+", min: 500, max: undefined },
];

function StorefrontContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { wishlist } = useStore();

  const urlQuery = searchParams.get("q") || "";
  const urlCategory = searchParams.get("category") || "All";
  const urlDeals = searchParams.get("deals") === "true";
  const urlWishlist = searchParams.get("wishlist") === "true";

  const [meta, setMeta] = useState<StoreMeta | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [slideIdx, setSlideIdx] = useState(0);

  const [selectedCategory, setSelectedCategory] = useState<string>(urlCategory);
  const [selectedBrand, setSelectedBrand] = useState<string>("All");
  const [pricePreset, setPricePreset] = useState<string>("all");
  const [minRating, setMinRating] = useState<number | undefined>(undefined);
  const [dealsOnly, setDealsOnly] = useState<boolean>(urlDeals);
  const [inStockOnly, setInStockOnly] = useState<boolean>(false);
  const [wishlistOnly, setWishlistOnly] = useState<boolean>(urlWishlist);
  const [sort, setSort] = useState<string>("featured");
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [displayLimit, setDisplayLimit] = useState<number>(24);

  useEffect(() => {
    setSelectedCategory(urlCategory);
    setDealsOnly(urlDeals);
    setWishlistOnly(urlWishlist);
  }, [urlCategory, urlDeals, urlWishlist]);

  useEffect(() => {
    api.getStoreMeta().then(setMeta).catch(console.error);
  }, []);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const preset = PRICE_PRESETS.find((p) => p.key === pricePreset);
        const list = await api.getProducts({
          q: urlQuery || undefined,
          category: selectedCategory,
          brand: selectedBrand,
          min_price: preset?.min,
          max_price: preset?.max,
          min_rating: minRating,
          deals_only: dealsOnly,
          sort,
        });
        if (active) {
          setProducts(list);
          setDisplayLimit(24);
        }
      } catch (err) {
        console.error("Failed loading products:", err);
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [urlQuery, selectedCategory, selectedBrand, pricePreset, minRating, dealsOnly, sort]);

  useEffect(() => {
    const t = setInterval(() => setSlideIdx((s) => (s + 1) % HERO_SLIDES.length), 6500);
    return () => clearInterval(t);
  }, []);

  const visibleProducts = products.filter((p) => {
    if (inStockOnly && p.stock_qty <= 0) return false;
    if (wishlistOnly && !wishlist.includes(p.id)) return false;
    return true;
  });

  const clearAllFilters = () => {
    setSelectedCategory("All");
    setSelectedBrand("All");
    setPricePreset("all");
    setMinRating(undefined);
    setDealsOnly(false);
    setInStockOnly(false);
    setWishlistOnly(false);
    setSort("featured");
    router.push("/");
  };

  const hasActiveFilters =
    Boolean(urlQuery) ||
    selectedCategory !== "All" ||
    selectedBrand !== "All" ||
    pricePreset !== "all" ||
    minRating !== undefined ||
    dealsOnly ||
    inStockOnly ||
    wishlistOnly;

  const currentSlide = HERO_SLIDES[slideIdx];

  return (
    <div className="pb-12">
      {/* Hero Banner Carousel */}
      {!urlQuery && !wishlistOnly && (
        <section className={`relative bg-gradient-to-r ${currentSlide.gradient} text-white overflow-hidden`}>
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 md:py-14 grid grid-cols-1 md:grid-cols-12 gap-8 items-center">
            <div className="md:col-span-7 space-y-4">
              <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-[11px] font-bold tracking-wider">
                <Sparkles className={`w-3.5 h-3.5 ${currentSlide.accent}`} />
                <span>{currentSlide.badge}</span>
              </span>
              <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black tracking-tight leading-[1.1]">
                {currentSlide.title}
              </h1>
              <p className="text-sm sm:text-base text-slate-300 max-w-xl leading-relaxed">
                {currentSlide.subtitle}
              </p>
              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  href={currentSlide.href}
                  className="px-6 py-3 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 font-extrabold text-sm shadow-lg transition"
                >
                  {currentSlide.ctaLabel}
                </Link>
                <Link
                  href="/orders"
                  className="px-5 py-3 rounded-xl bg-white/10 hover:bg-white/20 border border-white/20 text-white font-semibold text-sm transition"
                >
                  Track Active Orders
                </Link>
              </div>
            </div>

            <div className="md:col-span-5 flex justify-center">
              <div className="w-72 sm:w-80 h-60 rounded-2xl overflow-hidden border border-white/20 shadow-2xl bg-white p-4 flex items-center justify-center">
                <img
                  src={currentSlide.featuredImage}
                  alt={currentSlide.title}
                  className="w-full h-full object-contain"
                />
              </div>
            </div>
          </div>

          <button
            onClick={() => setSlideIdx((slideIdx - 1 + HERO_SLIDES.length) % HERO_SLIDES.length)}
            className="hidden sm:flex absolute left-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-black/40 hover:bg-black/70 text-white items-center justify-center transition"
            aria-label="Previous slide"
          >
            <ChevronLeft className="w-5 h-5" />
          </button>
          <button
            onClick={() => setSlideIdx((slideIdx + 1) % HERO_SLIDES.length)}
            className="hidden sm:flex absolute right-3 top-1/2 -translate-y-1/2 w-9 h-9 rounded-full bg-black/40 hover:bg-black/70 text-white items-center justify-center transition"
            aria-label="Next slide"
          >
            <ChevronRight className="w-5 h-5" />
          </button>

          <div className="flex justify-center space-x-2 pb-4">
            {HERO_SLIDES.map((_, idx) => (
              <button
                key={idx}
                onClick={() => setSlideIdx(idx)}
                className={`h-2 rounded-full transition-all ${
                  idx === slideIdx ? "w-7 bg-amber-400" : "w-2 bg-white/40 hover:bg-white/60"
                }`}
                aria-label={`Go to slide ${idx + 1}`}
              />
            ))}
          </div>
        </section>
      )}

      {/* Trust Bar + Category Cards */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-6 space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="flex items-center space-x-3">
            <Truck className="w-6 h-6 text-amber-600 shrink-0" />
            <div>
              <p className="text-xs font-bold text-slate-900">Free Express Delivery</p>
              <p className="text-[11px] text-slate-500">On orders above $50</p>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <RotateCcw className="w-6 h-6 text-emerald-600 shrink-0" />
            <div>
              <p className="text-xs font-bold text-slate-900">Easy 30-Day Returns</p>
              <p className="text-[11px] text-slate-500">Instant pickup &amp; refunds</p>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <ShieldCheck className="w-6 h-6 text-blue-600 shrink-0" />
            <div>
              <p className="text-xs font-bold text-slate-900">ShopSphere Assured</p>
              <p className="text-[11px] text-slate-500">Real-time stock &amp; warranties</p>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <Tag className="w-6 h-6 text-rose-600 shrink-0" />
            <div>
              <p className="text-xs font-bold text-slate-900">Extra 10% Off Code</p>
              <p className="text-[11px] text-slate-500">Apply coupon WELCOME10</p>
            </div>
          </div>
        </div>

        {/* Category Showcase Tiles */}
        {!hasActiveFilters && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
            {CATEGORY_CARDS.map((card) => (
              <button
                key={card.name}
                onClick={() => setSelectedCategory(card.name)}
                className="text-left bg-white rounded-xl border border-slate-200 hover:border-amber-400 p-4 shadow-sm hover:shadow transition group"
              >
                <div className="aspect-[16/10] rounded-lg overflow-hidden bg-white border border-slate-100 p-2 mb-3">
                  <img
                    src={card.image}
                    alt={card.name}
                    className="w-full h-full object-contain group-hover:scale-105 transition duration-300"
                  />
                </div>
                <h3 className="text-sm font-bold text-slate-900 group-hover:text-amber-700">
                  {card.name}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">{card.tagline}</p>
              </button>
            ))}
          </div>
        )}

        {/* Main Storefront Body: Sidebar Filters + Product Grid */}
        <div className="flex flex-col lg:flex-row gap-6 items-start">
          {/* Mobile Filter Trigger */}
          <div className="w-full flex items-center justify-between lg:hidden bg-white p-3 rounded-xl border border-slate-200">
            <button
              onClick={() => setMobileFiltersOpen(!mobileFiltersOpen)}
              className="inline-flex items-center space-x-2 text-xs font-bold text-slate-800"
            >
              <SlidersHorizontal className="w-4 h-4 text-amber-600" />
              <span>{mobileFiltersOpen ? "Hide Filters" : "Show Filters & Categories"}</span>
            </button>
            <span className="text-xs text-slate-500">{visibleProducts.length} products</span>
          </div>

          {/* Left Filter Sidebar */}
          <aside
            className={`${
              mobileFiltersOpen ? "block" : "hidden"
            } lg:block w-full lg:w-64 shrink-0 bg-white rounded-xl border border-slate-200 p-5 space-y-5 shadow-sm sticky top-28`}
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 className="text-sm font-extrabold text-slate-900 flex items-center space-x-1.5">
                <SlidersHorizontal className="w-4 h-4 text-amber-600" />
                <span>Filters</span>
              </h2>
              {hasActiveFilters && (
                <button
                  onClick={clearAllFilters}
                  className="text-xs font-semibold text-amber-700 hover:underline"
                >
                  Clear All
                </button>
              )}
            </div>

            {/* Category Filter */}
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Department</h3>
              <div className="space-y-1">
                <button
                  onClick={() => setSelectedCategory("All")}
                  className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-medium flex justify-between transition ${
                    selectedCategory === "All"
                      ? "bg-amber-50 text-amber-900 font-bold border border-amber-200"
                      : "text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <span>All Departments</span>
                  <span className="text-slate-400">{meta?.total_products ?? ""}</span>
                </button>
                {meta?.categories.map((c) => (
                  <button
                    key={c.name}
                    onClick={() => setSelectedCategory(c.name)}
                    className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-medium flex justify-between transition ${
                      selectedCategory === c.name
                        ? "bg-amber-50 text-amber-900 font-bold border border-amber-200"
                        : "text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <span>{c.name}</span>
                    <span className="text-slate-400">{c.count}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Availability & Quick Toggles */}
            <div className="space-y-2.5 pt-2 border-t border-slate-100">
              <label className="flex items-center space-x-2.5 cursor-pointer text-xs font-semibold text-slate-800">
                <input
                  type="checkbox"
                  checked={inStockOnly}
                  onChange={(e) => setInStockOnly(e.target.checked)}
                  className="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                />
                <span className="flex items-center space-x-1">
                  <PackageCheck className="w-3.5 h-3.5 text-emerald-600" />
                  <span>In Stock Only</span>
                </span>
              </label>

              <label className="flex items-center space-x-2.5 cursor-pointer text-xs font-semibold text-slate-800">
                <input
                  type="checkbox"
                  checked={dealsOnly}
                  onChange={(e) => setDealsOnly(e.target.checked)}
                  className="rounded border-slate-300 text-amber-500 focus:ring-amber-500"
                />
                <span className="flex items-center space-x-1">
                  <Zap className="w-3.5 h-3.5 text-red-600" />
                  <span>Top Deals (25%+ Off)</span>
                </span>
              </label>

              <label className="flex items-center space-x-2.5 cursor-pointer text-xs font-semibold text-slate-800">
                <input
                  type="checkbox"
                  checked={wishlistOnly}
                  onChange={(e) => setWishlistOnly(e.target.checked)}
                  className="rounded border-slate-300 text-rose-500 focus:ring-rose-500"
                />
                <span className="flex items-center space-x-1">
                  <Heart className="w-3.5 h-3.5 text-rose-500" />
                  <span>Saved Wishlist ({wishlist.length})</span>
                </span>
              </label>
            </div>

            {/* Price Filter */}
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Price Range</h3>
              <div className="space-y-1">
                {PRICE_PRESETS.map((p) => (
                  <button
                    key={p.key}
                    onClick={() => setPricePreset(p.key)}
                    className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs transition ${
                      pricePreset === p.key
                        ? "bg-slate-900 text-white font-bold"
                        : "text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Customer Rating */}
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Customer Rating</h3>
              {[4.5, 4.0].map((r) => (
                <button
                  key={r}
                  onClick={() => setMinRating(minRating === r ? undefined : r)}
                  className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs flex items-center space-x-1.5 transition ${
                    minRating === r
                      ? "bg-amber-50 text-amber-900 font-bold border border-amber-200"
                      : "text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <Star className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />
                  <span>{r} Stars &amp; Up</span>
                </button>
              ))}
            </div>

            {/* Brand Filter */}
            {meta?.brands && meta.brands.length > 0 && (
              <div className="space-y-2 pt-2 border-t border-slate-100">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Brand</h3>
                <select
                  value={selectedBrand}
                  onChange={(e) => setSelectedBrand(e.target.value)}
                  className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white text-slate-800 outline-none focus:ring-2 focus:ring-amber-400"
                >
                  <option value="All">All Brands</option>
                  {meta.brands.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </aside>

          {/* Product Results Area */}
          <div className="flex-1 w-full space-y-4">
            <div className="bg-white rounded-xl border border-slate-200 px-4 py-3 flex flex-wrap items-center justify-between gap-3 shadow-sm">
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
                <span>
                  Showing <strong className="text-slate-900">{visibleProducts.length}</strong>{" "}
                  {wishlistOnly ? "saved" : "verified"} products
                  {selectedCategory !== "All" && (
                    <span>
                      {" "}
                      in <strong className="text-slate-900">{selectedCategory}</strong>
                    </span>
                  )}
                  {urlQuery && (
                    <span>
                      {" "}
                      for &quot;<strong className="text-slate-900">{urlQuery}</strong>&quot;
                    </span>
                  )}
                </span>

                {hasActiveFilters && (
                  <button
                    onClick={clearAllFilters}
                    className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 text-[11px] font-medium"
                  >
                    <X className="w-3 h-3" />
                    <span>Reset</span>
                  </button>
                )}
              </div>

              <div className="flex items-center space-x-2">
                <label className="text-xs text-slate-500 font-medium">Sort by:</label>
                <select
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                  className="text-xs font-semibold border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-800 outline-none focus:ring-2 focus:ring-amber-400"
                >
                  <option value="featured">Featured &amp; Popular</option>
                  <option value="price_asc">Price: Low to High</option>
                  <option value="price_desc">Price: High to Low</option>
                  <option value="rating_desc">Avg. Customer Review</option>
                  <option value="discount_desc">Biggest % Discount</option>
                </select>
              </div>
            </div>

            {loading ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {[1, 2, 3, 4, 5, 6].map((n) => (
                  <div key={n} className="bg-white rounded-xl border border-slate-200 h-80 animate-pulse p-4" />
                ))}
              </div>
            ) : visibleProducts.length === 0 ? (
              <div className="bg-white rounded-xl border border-slate-200 p-12 text-center shadow-sm">
                <p className="text-base font-bold text-slate-900">
                  {wishlistOnly ? "Your wishlist is empty" : "No matching products found"}
                </p>
                <p className="text-xs text-slate-500 mt-1 mb-4">
                  {wishlistOnly
                    ? "Tap the heart icon on any item to save it for later comparison."
                    : "Try clearing filters or searching for headphones, laptop, sneakers, or espresso."}
                </p>
                <button
                  onClick={clearAllFilters}
                  className="px-5 py-2 rounded-lg bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold text-xs"
                >
                  View Full Catalog
                </button>
              </div>
            ) : (
              <div className="space-y-6">
                <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
                  {visibleProducts.slice(0, displayLimit).map((product) => (
                    <ProductCard key={product.id} product={product} />
                  ))}
                </div>

                {visibleProducts.length > displayLimit && (
                  <div className="bg-white rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3 shadow-sm">
                    <span className="text-xs text-slate-600">
                      Showing <strong>{Math.min(displayLimit, visibleProducts.length)}</strong> of{" "}
                      <strong>{visibleProducts.length}</strong> catalog products
                    </span>
                    <div className="flex items-center space-x-2">
                      <button
                        onClick={() => setDisplayLimit((l) => l + 18)}
                        className="px-4 py-2 rounded-lg bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold text-xs shadow-sm transition"
                      >
                        Load 18 More Products
                      </button>
                      <button
                        onClick={() => setDisplayLimit(visibleProducts.length)}
                        className="px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-800 font-semibold text-xs transition"
                      >
                        Show All ({visibleProducts.length})
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function HomePage() {
  return (
    <Suspense
      fallback={
        <div className="max-w-7xl mx-auto px-4 py-12 text-center text-sm text-slate-500">
          Loading ShopSphere catalog...
        </div>
      }
    >
      <StorefrontContent />
    </Suspense>
  );
}
