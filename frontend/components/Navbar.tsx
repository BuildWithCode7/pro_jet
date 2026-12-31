"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Search,
  ShoppingCart,
  MapPin,
  Package,
  Headphones,
  Heart,
  Zap,
  ChevronDown,
  Boxes,
  Sparkles,
} from "lucide-react";
import { useStore } from "@/components/StoreContext";

const QUICK_CATEGORIES = [
  "All",
  "Electronics",
  "Mobiles & Laptops",
  "Fashion & Apparel",
  "Furniture",
  "Home Decor",
  "Health & Medical",
  "Workout Supplements",
  "Home & Kitchen",
];

export default function Navbar() {
  const router = useRouter();
  const { itemCount, wishlist, setCartOpen, locationZip, setLocationZip } = useStore();
  const [searchInput, setSearchInput] = useState("");
  const [editingLoc, setEditingLoc] = useState(false);
  const [tempZip, setTempZip] = useState(locationZip);

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = searchInput.trim();
    router.push(trimmed ? `/?q=${encodeURIComponent(trimmed)}` : "/");
  }

  function handleLocSave(e: FormEvent) {
    e.preventDefault();
    if (tempZip.trim()) setLocationZip(tempZip.trim());
    setEditingLoc(false);
  }

  return (
    <header className="sticky top-0 z-40 shadow-md">
      {/* Primary Amazon/Flipkart-inspired Dark Header */}
      <div className="bg-[#1257cb] text-white">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          {/* Store Logo & Delivery Pincode */}
          <div className="flex items-center space-x-3 shrink-0">
            <Link href="/" className="flex items-center space-x-2 group">
              <div className="hidden sm:flex w-9 h-9 rounded-lg bg-gradient-to-br from-amber-400 to-orange-500 items-center justify-center text-slate-950 font-black text-base shadow">
                S
              </div>
              <div className="leading-tight">
                <span className="font-extrabold text-lg tracking-tight text-white">
                  Shop<span className="text-amber-400">Sphere</span>
                </span>
                <span className="block text-[9px] uppercase tracking-widest text-blue-100 font-semibold">
                  India • Online Store
                </span>
              </div>
            </Link>

            <div className="hidden xl:block relative">
              <button
                onClick={() => {
                  setTempZip(locationZip);
                  setEditingLoc(!editingLoc);
                }}
                className="flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg hover:bg-slate-900 border border-transparent hover:border-slate-700 text-left transition"
              >
                <MapPin className="w-4 h-4 text-amber-400 shrink-0" />
                <div className="leading-tight">
                  <span className="block text-[10px] text-blue-100">Deliver to</span>
                  <span className="text-xs font-bold text-white flex items-center">
                    {locationZip} <ChevronDown className="w-3 h-3 ml-0.5 text-blue-100" />
                  </span>
                </div>
              </button>

              {editingLoc && (
                <form
                  onSubmit={handleLocSave}
                  className="absolute left-0 top-12 w-60 bg-white text-slate-900 p-3 rounded-xl shadow-xl border border-slate-200 z-50 space-y-2"
                >
                  <p className="text-xs font-bold text-slate-800">Delivery PIN code</p>
                  <input
                    type="text"
                    value={tempZip}
                    onChange={(e) => setTempZip(e.target.value)}
                    placeholder="e.g. 560001" inputMode="numeric" pattern="[1-9][0-9]{5}" maxLength={6} required
                    className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-amber-500 outline-none"
                  />
                  <div className="flex justify-end space-x-2">
                    <button
                      type="button"
                      onClick={() => setEditingLoc(false)}
                      className="text-xs text-slate-500 hover:text-slate-700"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="px-3 py-1 bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold text-xs rounded-lg"
                    >
                      Apply
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>

          {/* Wide Instant Search Bar */}
          <form onSubmit={handleSearchSubmit} className="flex-1 max-w-2xl min-w-0 hidden sm:flex">
            <div className="flex w-full rounded-lg overflow-hidden bg-white focus-within:ring-2 focus-within:ring-amber-400">
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search for products, brands and more"
                className="flex-1 min-w-0 px-4 py-2 text-sm text-slate-900 placeholder:text-slate-500 outline-none"
              />
              <button
                type="submit"
                className="px-4 bg-amber-400 hover:bg-amber-500 text-slate-950 font-bold flex items-center justify-center transition"
                aria-label="Search Products"
              >
                <Search className="w-4 h-4" />
              </button>
            </div>
          </form>

          {/* Right Marketplace Actions */}
          <nav className="flex items-center space-x-1.5 sm:space-x-2.5 shrink-0">
            <Link
              href="/search-agent"
              className="hidden lg:flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg bg-blue-800 hover:bg-blue-900 border border-amber-400/40 text-xs font-bold text-amber-300 transition"
              title="AI Product Search & Availability Agent"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span>AI Search</span>
            </Link>

            <Link
              href="/?wishlist=true"
              className="hidden sm:flex items-center space-x-1 px-2.5 py-1.5 rounded-lg hover:bg-slate-900 text-xs font-semibold transition"
              title="Saved Wishlist"
            >
              <Heart className="w-4 h-4 text-rose-400" />
              <span className="hidden xl:inline">Saved</span>
              {wishlist.length > 0 && (
                <span className="px-1.5 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                  {wishlist.length}
                </span>
              )}
            </Link>

            <Link href="/account" className="px-2 text-xs font-semibold hover:underline">Account</Link>
            <Link
              href="/orders" aria-label="My orders"
              className="flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg hover:bg-slate-900 text-xs font-semibold transition"
            >
              <Package className="w-4 h-4 text-amber-400" />
              <div className="hidden md:block leading-tight">
                <span className="block text-[10px] text-blue-100">Returns</span>
                <span>&amp; Orders</span>
              </div>
              <span className="hidden sm:block md:hidden">Orders</span>
            </Link>

            <Link
              href="/inventory"
              className="hidden lg:flex items-center space-x-1 px-2.5 py-1.5 rounded-lg hover:bg-slate-900 text-xs font-semibold text-slate-200 transition"
              title="Live Seller Stock & Product Catalog"
            >
              <Boxes className="w-4 h-4 text-sky-400" />
              <span>Stock Desk</span>
            </Link>

            <Link
              href="/chat"
              className="hidden xl:flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg hover:bg-slate-900 text-xs font-semibold text-slate-200 transition"
              title="24/7 Customer Support"
            >
              <Headphones className="w-4 h-4 text-emerald-400" />
              <span>Support</span>
            </Link>

            <button
              aria-label={"Cart, " + itemCount + " items"} onClick={() => setCartOpen(true)}
              className="relative flex items-center space-x-2 px-3 py-2 rounded-lg bg-blue-800 hover:bg-blue-900 border border-slate-700 transition"
            >
              <ShoppingCart className="w-5 h-5 text-amber-400" />
              <span className="hidden sm:block text-xs font-bold">Cart</span>
              <span className="min-w-[20px] h-5 px-1.5 rounded-full bg-amber-400 text-slate-950 text-[11px] font-black flex items-center justify-center">
                {itemCount}
              </span>
            </button>
          </nav>
        </div>
      </div>

      <form onSubmit={handleSearchSubmit} className="flex gap-2 bg-[#1257cb] px-3 pb-3 sm:hidden">
        <input type="search" value={searchInput} onChange={e => setSearchInput(e.target.value)}
          aria-label="Search products" placeholder="Search products and brands" className="min-w-0 flex-1 rounded-lg px-3 py-2 text-sm"/>
        <button aria-label="Search" className="rounded-lg bg-amber-400 px-4"><Search className="h-5 w-5"/></button>
      </form>
      {/* Secondary Category Strip */}
      <div className="bg-[#093a91] text-white border-b border-blue-900">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-10 flex items-center justify-between overflow-x-auto no-scrollbar">
          <div className="flex items-center space-x-1 sm:space-x-2 text-xs font-medium whitespace-nowrap">
            <Link href="/fashion-studio" className="px-2 py-1 text-amber-300 font-bold">Virtual Trial Room</Link>
            {QUICK_CATEGORIES.map((cat) => (
              <Link
                key={cat}
                href={cat === "All" ? "/" : `/?category=${encodeURIComponent(cat)}`}
                className="px-2.5 py-1 rounded hover:bg-slate-700 hover:text-white transition"
              >
                {cat}
              </Link>
            ))}
            <Link
              href="/?deals=true"
              className="inline-flex items-center space-x-1 px-2.5 py-1 rounded text-amber-300 hover:bg-slate-700 font-bold transition"
            >
              <Zap className="w-3.5 h-3.5" />
              <span>Today&apos;s Deals</span>
            </Link>
          </div>
          <div className="hidden lg:flex items-center space-x-3 text-[11px] text-slate-300 whitespace-nowrap pl-4">
            <Link href="/order-agent" className="text-sky-300 hover:text-white font-semibold">
              Order AI
            </Link>
            <span>&bull;</span>
            <Link href="/returns-agent" className="text-emerald-300 hover:text-white font-semibold">
              Returns AI
            </Link>
            <span>&bull;</span>
            <Link href="/inbox" className="hover:text-white">
              Agent Inbox
            </Link>
            <span>&bull;</span>
            <Link href="/knowledge" className="hover:text-white">
              Policies KB
            </Link>
          </div>
        </div>
      </div>
    </header>
  );
}
