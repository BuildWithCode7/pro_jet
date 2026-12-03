"use client";

import { useState } from "react";
import Link from "next/link";
import { MessageSquare, Send, ShieldCheck, AlertTriangle, Sparkles, ArrowRight } from "lucide-react";
import { api } from "@/lib/api";

interface ChatTurn {
  role: "customer" | "bot";
  text: string;
  citations?: any[];
  status?: string;
  category?: string;
  priority?: string;
  ticketId?: string;
}

const SAMPLE_PROMPTS = [
  "What is your monthly uptime SLA and SOC 2 compliance status?",
  "I was charged twice on my latest invoice and need a refund.",
  "My integration is broken and returning an error.",
];

export default function LiveChatPortalPage() {
  const [email, setEmail] = useState("customer@acmecorp.com");
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      role: "bot",
      text: "Welcome to SupportOps Live Chat! Every factual statement I make is verified against our approved support knowledge base. Sensitive requests (billing/refunds/security) are escalated to a human specialist.",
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
          text: res.reply,
          citations: res.citations,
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
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between mb-6 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Customer Live Chat Portal</h1>
          <p className="text-sm text-slate-500 mt-1">
            Real-time customer support powered by Groq / Gemini, Sentence Transformers RAG, and human escalation.
          </p>
        </div>
        {ticketId && (
          <Link
            href={`/tickets/${ticketId}`}
            className="inline-flex items-center px-3.5 py-2 rounded-lg text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800"
          >
            Inspect Ticket in Agent Inbox <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
          </Link>
        )}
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
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden flex flex-col h-[520px]">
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
                    text: "Started a fresh support conversation. How can I help you today?",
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
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm space-y-2 ${
                  turn.role === "customer"
                    ? "bg-slate-900 text-white"
                    : "bg-white border border-slate-200 text-slate-800 shadow-sm"
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{turn.text}</p>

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
            placeholder="Type your support message or answer clarifying questions..."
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
