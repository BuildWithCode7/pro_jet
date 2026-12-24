"use client";
import { budgetToUsd } from "@/lib/money";


import { FormEvent, useState } from "react";
import { Search, Sparkles } from "lucide-react";
import { api, SearchAgentResponse } from "@/lib/api";
import { useStore } from "@/components/StoreContext";
import { SearchSummaryCard } from "./_components/SearchSummaryCard";
import { SearchMatchCard } from "./_components/SearchMatchCard";

const SAMPLE_QUERIES = [
  "Do you have a burgundy cotton hoodie in size L under ₹5,600?",
  "Looking for 2kg chocolate whey protein isolate — check availability",
  "Search slim fit stretch denim jeans waist 34W indigo",
  "Is a digital blood pressure monitor with wide cuff available?",
  "Do you have wireless ANC headphones in black under ₹16,000?",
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
      const resumeThread = response?.status === "awaiting_clarification" ? threadId : null;
      const result = await api.searchAgent({
        query: budgetToUsd(inputQuery.trim()),
        thread_id: resumeThread,
      });
      setResponse(result);
      setThreadId(result.thread_id);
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

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="bg-slate-950 text-white rounded-2xl p-6 sm:p-8 shadow-md space-y-5">
        <div className="space-y-1">
          <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-400/15 border border-amber-400/30 text-amber-300 text-[11px] font-bold">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Agent #1 — LangGraph Inventory &amp; Variant Search Agent</span>
          </span>
          <h1 className="text-2xl sm:text-3xl font-black tracking-tight">
            Natural-Language Product &amp; Stock Search Agent
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
            Describe what you want (type, color, size, weight, flavor, brand, or budget). The agent extracts your
            requirements, checks live SKUs &amp; variants in our database, and tells you exact availability.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Do you have a burgundy hoodie in size L under ₹5,600?"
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

      {response && (
        <div className="space-y-6">
          <SearchSummaryCard response={response} />

          {response.matches.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {response.matches.map((item) => (
                <SearchMatchCard
                  key={item.id}
                  item={item}
                  onAddToCart={(product) => addToCart(product, undefined, 1, true)}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
