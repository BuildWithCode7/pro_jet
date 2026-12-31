"use client";
import { shoppingTurn } from "@/lib/money";

import { inr } from "@/lib/money";


import { useState } from "react";
import ResearchPapers, { type Paper } from "@/components/ResearchPapers";
import Link from "next/link";
import { MessageSquare, X, Send, ShieldCheck, AlertTriangle, ShoppingCart, Sparkles, Shirt } from "lucide-react";
import { api, cartVariant, trialRoomLink, SearchMatchProduct } from "@/lib/api";
import { useStore } from "@/components/StoreContext";

interface ChatMsg {
  role: "user" | "bot";
  text: string;
  papers?: Paper[];
  afterProducts?: string;
  citations?: any[];
  matchedProducts?: SearchMatchProduct[];
  status?: string;
  ticketId?: string;
}

export default function ChatWidget() {
  const { addToCart } = useStore();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "bot",
      text: "Hi! I'm ShopSphere AI. Ask me to search items by type, color, size, or budget (e.g., 'burgundy hoodie size L'), check stock, or get support help. Try /arxiv attention mechanisms to search public papers on arXiv.",
    },
  ]);
  const [sending, setSending] = useState(false);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || sending) return;

    const userText = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: userText }]);
    setSending(true);

    try {
      const res = await api.supportChat({
        message: userText,
        ticket_id: ticketId,
        customer_email: "widget.visitor@example.com",
      });
      setTicketId(res.ticket_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          ...shoppingTurn(res.reply, res.matched_products?.length ?? 0),
          papers: res.papers,
          citations: res.citations,
          matchedProducts: res.matched_products,
          status: res.status,
          ticketId: res.ticket_id,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          text: `Support assistant unavailable: ${err.message}`,
          status: "error",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {open ? (
        <div className="w-80 sm:w-96 max-w-[calc(100vw-2rem)] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden max-h-[540px]">
          <div className="bg-slate-900 text-white px-2 sm:px-3 py-3 flex items-center gap-2">
            <div className="flex min-w-0 flex-1 items-center sm:gap-2">
              <Sparkles className="hidden sm:block w-4 h-4 shrink-0 text-amber-400" />
              <div>
                <div className="text-xs font-bold">ShopSphere AI Assistant</div>
                <div className="text-[10px] text-slate-300">Product Search Agent + Support Help</div>
              </div>
            </div>
            <Link
              href="/fashion-studio"
              onClick={() => setOpen(false)}
              className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-amber-400 px-2 py-2 text-[10px] sm:text-[11px] font-bold text-slate-950 hover:bg-amber-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              <Shirt aria-hidden="true" className="hidden sm:block h-3.5 w-3.5" />
              Virtual Try-On
            </Link>
            <button aria-label="Close chat" onClick={() => setOpen(false)} className="shrink-0 p-1 text-slate-300 hover:text-white">
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-slate-50 text-xs">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[88%] rounded-xl px-3 py-2 space-y-2 ${
                    m.role === "user"
                      ? "bg-slate-900 text-white"
                      : "bg-white border border-slate-200 text-slate-800 shadow-sm"
                  }`}
                >
                  <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p>
                <ResearchPapers papers={m.papers} />

                  {m.matchedProducts && m.matchedProducts.length > 0 && (
                    <div className="space-y-1.5 pt-1 border-t border-slate-100">
                      {m.matchedProducts.map((p) => (
                        <div
                          key={p.id}
                          className="flex items-center justify-between gap-2 p-2 rounded-lg bg-slate-50 border border-slate-200"
                        >
                          <Link
                            href={`/products/${p.slug}`}
                            onClick={() => setOpen(false)}
                            className="flex items-center space-x-2 min-w-0 flex-1"
                          >
                            <img
                              src={p.image_url}
                              alt={p.title}
                              className="w-10 h-10 rounded bg-white p-0.5 object-contain border border-slate-200 shrink-0"
                            />
                            <div className="min-w-0">
                              <p className="font-semibold text-[11px] text-slate-900 truncate">{p.title}</p>
                            {p.availability_status === "partial_match" && (
                              <p className="text-[11px] font-semibold text-amber-800">
                                Alternative · Missing {p.missing_attributes.join(", ")}
                              </p>
                            )}
                              <p className="text-[10px] text-slate-600">
                                <strong>{inr(p.price)}</strong> &bull;{" "}
                                <span className={p.stock_qty > 0 ? "text-emerald-700 font-bold" : "text-red-600"}>
                                  {p.stock_qty > 0 ? `${p.stock_qty} in stock` : "Out of Stock"}
                                </span>
                              </p>
                            </div>
                          </Link>
                          {trialRoomLink(p) && <Link href={trialRoomLink(p)!} onClick={() => setOpen(false)}
                            className="text-[10px] text-blue-700 font-semibold">Try on</Link>}
                          <button
                            type="button"
                            disabled={p.stock_qty <= 0}
                            onClick={() => addToCart(p, cartVariant(p), 1, false)}
                            className="p-1.5 rounded bg-amber-400 hover:bg-amber-500 disabled:bg-slate-200 text-slate-950 shrink-0"
                            title="Add to Cart"
                          >
                            <ShoppingCart className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {m.afterProducts && <p className="whitespace-pre-wrap leading-relaxed">{m.afterProducts}</p>}
                {m.citations && m.citations.length > 0 && (
                    <div className="pt-1 border-t border-slate-100 flex flex-wrap gap-1">
                      {m.citations.map((c, i) => (
                        <span
                          key={i}
                          className="inline-flex items-center px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-800 text-[10px] font-mono border border-emerald-200"
                        >
                          <ShieldCheck className="w-2.5 h-2.5 mr-1" />
                          {c.source_title || c.claim_id}
                        </span>
                      ))}
                    </div>
                  )}

                  {(m.status === "escalated" || m.status === "pending_agent_review") && m.ticketId && (
                    <Link
                      href={`/tickets/${m.ticketId}`}
                      className="inline-flex items-center text-[10px] font-semibold text-amber-700 hover:underline"
                    >
                      <AlertTriangle className="w-3 h-3 mr-1" /> View in Agent Inbox &rarr;
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={handleSend} className="p-2.5 bg-white border-t border-slate-200 flex items-center space-x-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Search item (size, color) or ask support..."
              className="flex-1 px-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
            <button
              type="submit"
              disabled={sending}
              className="p-2 rounded-lg bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      ) : (
        <button
          onClick={() => setOpen(true)}
          className="inline-flex items-center space-x-2 px-4 py-3 rounded-full bg-slate-900 text-white shadow-lg hover:bg-slate-800 transition text-xs font-semibold border border-amber-400/30"
        >
          <MessageSquare className="w-4 h-4 text-amber-400" />
          <span>ShopSphere AI Chat</span>
        </button>
      )}
    </div>
  );
}
