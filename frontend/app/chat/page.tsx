"use client";
import { shoppingTurn } from "@/lib/money";

import { inr } from "@/lib/money";


import { useState } from "react";
import ResearchPapers, { type Paper } from "@/components/ResearchPapers";
import Link from "next/link";
import { Send, ShieldCheck, AlertTriangle, Sparkles, ArrowRight, ShoppingCart, PackageCheck } from "lucide-react";
import { api, cartVariant, trialRoomLink, SearchMatchProduct } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

interface ChatTurn {
  role: "customer" | "bot";
  text: string;
  papers?: Paper[];
  afterProducts?: string;
  citations?: any[];
  matchedProducts?: SearchMatchProduct[];
  parsedFilters?: Record<string, any>;
  status?: string;
  category?: string;
  priority?: string;
  ticketId?: string;
}

const SAMPLE_PROMPTS = [
  "Find research papers on graph neural networks",
  "Do you have a burgundy cotton hoodie in size L under ₹5,600?",
  "Track order ORD-2026-1003",
  "Check return eligibility for order ORD-2026-1002",
  "I was charged twice on my latest invoice and need a refund.",
];

export default function LiveChatPortalPage() {
  const { addToCart } = useStore();
  const [email, setEmail] = useState("customer@shopsphere.com");
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      role: "bot",
      text: "Welcome to ShopSphere AI Concierge! Ask me to find products by type, size, color, flavor, or budget—or ask billing/support policy questions (which route to verified human agents when needed). Use /arxiv followed by a public topic or paper ID to search arXiv.",
    },
  ]);
  const [sending, setSending] = useState(false);

  async function sendMessage(text: string) {
    if (!text.trim() || sending) return;
    setTurns((prev) => [...prev, { role: "customer", text }]);
    setInput("");
    setSending(true);

    try {
      const res = await api.supportChat({
        message: text,
        ticket_id: ticketId,
        customer_email: email,
      });
      setTicketId(res.ticket_id);
      setTurns((prev) => [
        ...prev,
        {
          role: "bot",
          ...shoppingTurn(res.reply, res.matched_products?.length ?? 0),
          papers: res.papers,
          citations: res.citations,
          matchedProducts: res.matched_products,
          parsedFilters: res.search_parsed_query,
          status: res.status,
          category: res.category,
          priority: res.priority,
          ticketId: res.ticket_id,
        },
      ]);
    } catch (err: any) {
      setTurns((prev) => [
        ...prev,
        {
          role: "bot",
          text: `Error: ${err.message}`,
          status: "error",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between mb-6 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">ShopSphere AI Chat Concierge</h1>
          <Link href="/fashion-studio" className="font-semibold text-blue-700">Build an outfit and try it on →</Link>
          <p className="text-sm text-slate-500 mt-1">
            Routes product inquiries to the live Search Agent &amp; routes policy/billing support through governed LangGraph agents.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/search-agent"
            className="inline-flex items-center px-3 py-2 rounded-lg text-xs font-bold bg-amber-400 hover:bg-amber-500 text-slate-950"
          >
            <Sparkles className="w-3.5 h-3.5 mr-1.5" />
            Search Agent
          </Link>
          <Link
            href="/order-agent"
            className="inline-flex items-center px-3 py-2 rounded-lg text-xs font-bold bg-sky-100 hover:bg-sky-200 text-sky-900"
          >
            Order Agent
          </Link>
          <Link
            href="/returns-agent"
            className="inline-flex items-center px-3 py-2 rounded-lg text-xs font-bold bg-emerald-100 hover:bg-emerald-200 text-emerald-900"
          >
            Returns Agent
          </Link>
          {ticketId && (
            <Link
              href={`/tickets/${ticketId}`}
              className="inline-flex items-center px-3.5 py-2 rounded-lg text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800"
            >
              Inspect Ticket <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
            </Link>
          )}
        </div>
      </div>

      {/* Quick Test Prompts */}
      <div className="mb-4 flex flex-wrap gap-2">
        {SAMPLE_PROMPTS.map((sample, i) => (
          <button
            key={i}
            type="button"
            onClick={() => sendMessage(sample)}
            disabled={sending}
            className="text-xs px-3 py-1.5 rounded-full bg-white border border-slate-200 text-slate-700 hover:bg-slate-100 transition flex items-center space-x-1.5"
          >
            <Sparkles className="w-3 h-3 text-amber-500" />
            <span>{sample}</span>
          </button>
        ))}
      </div>

      {/* Chat Container */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden flex flex-col h-[560px]">
        <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs">
          <div className="flex items-center space-x-2">
            <span className="font-semibold text-slate-700">Customer Email:</span>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="px-2.5 py-1 rounded border border-slate-300 text-xs bg-white"
            />
          </div>
          {ticketId && (
            <button
              type="button"
              onClick={() => {
                setTicketId(null);
                setTurns([
                  {
                    role: "bot",
                    text: "Started a fresh conversation. What product or order can I help you with?",
                  },
                ]);
              }}
              className="text-xs font-semibold text-brand-600 hover:underline"
            >
              + New Conversation
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 bg-slate-50">
          {turns.map((turn, idx) => (
            <div key={idx} className={`flex ${turn.role === "customer" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm space-y-3 ${
                  turn.role === "customer"
                    ? "bg-slate-900 text-white"
                    : "bg-white border border-slate-200 text-slate-800 shadow-sm"
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{turn.text}</p>
                <ResearchPapers papers={turn.papers} />

                {/* Live Product Cards from Search Agent */}
                {turn.matchedProducts && turn.matchedProducts.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-slate-100">
                    {turn.matchedProducts.map((p) => (
                      <div
                        key={p.id}
                        className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-col justify-between space-y-2 text-xs"
                      >
                        <div className="flex space-x-2.5">
                          <Link href={`/products/${p.slug}`} className="w-14 h-14 bg-white rounded-lg border border-slate-200 p-1 shrink-0">
                            <img src={p.image_url} alt={p.title} className="w-full h-full object-contain" />
                          </Link>
                          <div className="min-w-0">
                            <Link href={`/products/${p.slug}`} className="font-bold text-slate-900 hover:text-amber-700 line-clamp-2 text-[11px]">
                              {p.title}
                            </Link>
                            {p.availability_status === "partial_match" && (
                              <p className="text-[11px] font-semibold text-amber-800">
                                Alternative · Missing {p.missing_attributes.join(", ")}
                              </p>
                            )}
                            <p className="font-mono text-[10px] text-slate-400 mt-0.5">{p.sku}</p>
                            <div className="flex items-center space-x-2 mt-1">
                              <span className="font-black text-slate-950">{inr(p.price)}</span>
                              <span className={`inline-flex items-center space-x-0.5 text-[10px] font-bold ${p.stock_qty > 0 ? "text-emerald-700" : "text-red-600"}`}>
                                <PackageCheck className="w-3 h-3" />
                                <span>{p.stock_qty > 0 ? `${p.stock_qty} left` : "Out of Stock"}</span>
                              </span>
                            </div>
                          </div>
                        </div>
                        {trialRoomLink(p) && <Link href={trialRoomLink(p)!}
                          className="block text-center text-xs text-blue-700 font-semibold">Build a look with this item</Link>}
                        <button
                          type="button"
                          disabled={p.stock_qty <= 0}
                          onClick={() => addToCart(p, cartVariant(p), 1, true)}
                          className="w-full py-1.5 rounded-lg bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 text-slate-950 font-bold text-[11px] flex items-center justify-center space-x-1"
                        >
                          <ShoppingCart className="w-3 h-3" />
                          <span>Add to Cart</span>
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {turn.afterProducts && <p className="whitespace-pre-wrap leading-relaxed">{turn.afterProducts}</p>}
                {turn.citations && turn.citations.length > 0 && (
                  <div className="pt-2 border-t border-slate-100 space-y-1">
                    <div className="text-[10px] font-bold uppercase text-slate-400">
                      Verified Knowledge Sources
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {turn.citations.map((c, i) => (
                        <span
                          key={i}
                          className="inline-flex items-center px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 text-[11px] font-mono border border-emerald-200"
                        >
                          <ShieldCheck className="w-3 h-3 mr-1" />
                          {c.source_title || c.claim_id} ({c.status})
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {turn.status && (
                  <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1">
                    <span>
                      Status: <strong className="uppercase">{turn.status}</strong>
                      {turn.category ? ` • ${turn.category} (${turn.priority})` : ""}
                    </span>
                    {(turn.status === "escalated" || turn.status === "pending_agent_review") && turn.ticketId && (
                      <Link href={`/tickets/${turn.ticketId}`} className="text-amber-700 font-semibold hover:underline flex items-center">
                        <AlertTriangle className="w-3 h-3 mr-1" /> Review Escalation
                      </Link>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="p-4 bg-white border-t border-slate-200 flex items-center space-x-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask by product type, size, color, price—or ask support questions..."
            className="flex-1 px-4 py-2.5 text-sm rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-slate-900"
          />
          <button
            type="submit"
            disabled={sending}
            className="inline-flex items-center px-4 py-2.5 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="w-4 h-4 mr-1.5" />
            {sending ? "Thinking..." : "Send"}
          </button>
        </form>
      </div>
    </div>
  );
}
