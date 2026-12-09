"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  Search,
  CheckCircle2,
  AlertCircle,
  XCircle,
  ShoppingCart,
  PackageCheck,
  Truck,
  ShieldCheck,
  Tag,
} from "lucide-react";
import { api, SearchAgentResponse } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

const SAMPLE_QUERIES = [
  "Do you have a burgundy cotton hoodie in size L under $70?",
  "Looking for 2kg chocolate whey protein isolate — check availability",
  "Search slim fit stretch denim jeans waist 34W indigo",
  "Is a digital blood pressure monitor with wide cuff available?",
  "Do you have wireless ANC headphones in black under $200?",
  "Looking for insulated puffer jacket in size XXXL",
];

export default function SearchAgentPage() {
  const { addToCart } = useStore();
  const [query, setQuery] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<SearchAgentResponse | null>(null);

  async function runSearch(inputQuery: string) {
    if (!inputQuery.trim() || loading) return;
    setLoading(true);
    setError(null);
    setQuery(inputQuery);
    try {
      const activeThread = response?.status === "awaiting_clarification" ? threadId : null;
      const res = await api.searchAgent({
        query: inputQuery.trim(),
        thread_id: activeThread,
      });
      setResponse(res);
      setThreadId(res.thread_id);
    } catch (err: any) {
      setError(err.message || "Search agent failed to respond");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    runSearch(query);
  }

  const parsedEntries = response
    ? Object.entries(response.parsed_query || {}).filter(
        ([k, v]) =>
          v !== null &&
          v !== undefined &&
          v !== false &&
          !(Array.isArray(v) && v.length === 0) &&
          k !== "needs_clarification" &&
          k !== "clarifying_question"
      )
    : [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="bg-slate-950 text-white rounded-2xl p-6 sm:p-8 shadow-md space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-400/15 border border-amber-400/30 text-amber-300 text-[11px] font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Agent #1 — LangGraph Inventory &amp; Variant Search Agent</span>
            </span>
            <h1 className="text-2xl sm:text-3xl font-black tracking-tight">
              Natural-Language Product &amp; Stock Search Agent
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
              Describe what you want (type, color, size, weight, flavor, brand, or budget). The agent extracts your requirements, checks all live SKUs &amp; variants in our database, and tells you exact availability.
            </p>
          </div>
        </div>

        {/* Search Form */}
        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Do you have a burgundy hoodie in size L under $70?"
              className="w-full pl-10 pr-4 py-3 rounded-xl bg-white text-slate-900 text-sm placeholder:text-slate-400 outline-none focus:ring-2 focus:ring-amber-400"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3 rounded-xl bg-amber-400 hover:bg-amber-500 disabled:opacity-50 text-slate-950 font-black text-sm shadow transition shrink-0"
          >
            {loading ? "Agent Searching..." : "Check Availability"}
          </button>
        </form>

        {/* Quick Sample Pills */}
        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUERIES.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => runSearch(sq)}
              disabled={loading}
              className="px-3 py-1.5 rounded-full bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 text-xs transition"
            >
              &ldquo;{sq}&rdquo;
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs font-medium">
          {error}
        </div>
      )}

      {/* Agent Output & Results */}
      {response && (
        <div className="space-y-6">
          {/* Verdict + Extracted Filters Card */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center space-x-2">
                {response.availability_verdict === "available" ? (
                  <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-extrabold">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>AVAILABLE ({response.exact_count} exact match)</span>
                  </span>
                ) : response.availability_verdict === "partial_match" ? (
                  <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-extrabold">
                    <AlertCircle className="w-4 h-4" />
                    <span>PARTIAL MATCH ({response.partial_count} close option)</span>
                  </span>
                ) : response.availability_verdict === "clarification_needed" ? (
                  <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-purple-100 text-purple-800 text-xs font-extrabold">
                    <AlertCircle className="w-4 h-4" />
                    <span>CLARIFICATION NEEDED</span>
                  </span>
                ) : (
                  <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-red-100 text-red-800 text-xs font-extrabold">
                    <XCircle className="w-4 h-4" />
                    <span>NOT AVAILABLE ({response.availability_verdict.toUpperCase()})</span>
                  </span>
                )}
                <span className="text-xs text-slate-500 font-mono">
                  Checked {response.total_catalog_checked} SKUs &bull; Thread {response.thread_id}
                </span>
              </div>
            </div>

            <p className="text-sm text-slate-900 leading-relaxed font-medium bg-slate-50 p-4 rounded-xl border border-slate-200">
              {response.reply}
            </p>

            {/* Structured Attributes Extracted by LLM */}
            {parsedEntries.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 flex items-center space-x-1">
                  <Tag className="w-3.5 h-3.5 text-amber-600" />
                  <span>Agent Extracted Requirements</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  {parsedEntries.map(([k, v]) => (
                    <span
                      key={k}
                      className="px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-800"
                    >
                      <strong className="text-slate-500 uppercase text-[10px] mr-1">{k}:</strong>
                      <span className="font-semibold">
                        {Array.isArray(v) ? v.join(", ") : String(v)}
                      </span>
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Matched Products Grid */}
          {response.matches.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {response.matches.map((item) => (
                <div
                  key={item.id}
                  className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col justify-between"
                >
                  <div>
                    <Link
                      href={`/products/${item.slug}`}
                      className="block aspect-[5/4] bg-white border-b border-slate-100 p-4 relative"
                    >
                      <img
                        src={item.image_url}
                        alt={item.title}
                        className="w-full h-full object-contain"
                      />
                      <span
                        className={`absolute top-3 left-3 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase ${
                          item.availability_status === "available"
                            ? "bg-emerald-600 text-white"
                            : item.availability_status === "partial_match"
                            ? "bg-amber-400 text-slate-950"
                            : "bg-red-600 text-white"
                        }`}
                      >
                        {item.availability_status === "available"
                          ? "Exact Match"
                          : item.availability_status === "partial_match"
                          ? "Alternative Variant"
                          : "Out of Stock"}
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
                          <span className="text-lg font-black text-slate-950">
                            ${item.price.toFixed(2)}
                          </span>
                          {item.mrp > item.price && (
                            <span className="text-xs text-slate-400 line-through">
                              ${item.mrp.toFixed(2)}
                            </span>
                          )}
                        </div>
                        <span
                          className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[11px] font-bold ${
                            item.stock_qty > 0
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-red-100 text-red-700"
                          }`}
                        >
                          <PackageCheck className="w-3.5 h-3.5" />
                          <span>
                            {item.stock_qty > 0 ? `${item.stock_qty} units in stock` : "0 in stock"}
                          </span>
                        </span>
                      </div>

                      <p className="text-xs text-slate-600">{item.availability_reason}</p>

                      {/* Matched vs Missing Attributes */}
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

                      {/* Available Variants Summary */}
                      {item.variants && item.variants.length > 0 && (
                        <div className="text-[11px] text-slate-600 bg-slate-50 p-2 rounded-lg border border-slate-100 space-y-1">
                          {item.variants.map((v: any) => (
                            <div key={v.name}>
                              <strong>{v.name}:</strong> {(v.options || []).join(", ")}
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
                        disabled={item.stock_qty <= 0}
                        onClick={() => addToCart(item, undefined, 1, true)}
                        className="py-2 rounded-lg bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1 transition"
                      >
                        <ShoppingCart className="w-3.5 h-3.5" />
                        <span>Add to Cart</span>
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
