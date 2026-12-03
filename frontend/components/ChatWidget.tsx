"use client";

import { useState } from "react";
import Link from "next/link";
import { MessageSquare, X, Send, ShieldCheck, AlertTriangle } from "lucide-react";
import { api } from "@/lib/api";

interface ChatMsg {
  role: "user" | "bot";
  text: string;
  citations?: any[];
  status?: string;
  ticketId?: string;
}

export default function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "bot",
      text: "Hi! Ask me anything about our platform, SLAs, security, or billing. Answers are grounded in verified documentation.",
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
          text: res.reply,
          citations: res.citations,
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
        <div className="w-80 sm:w-96 bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden max-h-[520px]">
          <div className="bg-slate-900 text-white px-4 py-3 flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <MessageSquare className="w-4 h-4 text-emerald-400" />
              <div>
                <div className="text-xs font-bold">Customer Support Chat</div>
                <div className="text-[10px] text-slate-300">Citation-verified AI + Agent escalation</div>
              </div>
            </div>
            <button onClick={() => setOpen(false)} className="text-slate-300 hover:text-white">
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-slate-50 text-xs">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[85%] rounded-xl px-3 py-2 space-y-1.5 ${
                    m.role === "user"
                      ? "bg-slate-900 text-white"
                      : "bg-white border border-slate-200 text-slate-800 shadow-sm"
                  }`}
                >
                  <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p>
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
              placeholder="Ask a support question..."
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
          className="inline-flex items-center space-x-2 px-4 py-3 rounded-full bg-slate-900 text-white shadow-lg hover:bg-slate-800 transition text-xs font-semibold"
        >
          <MessageSquare className="w-4 h-4 text-emerald-400" />
          <span>Support Chat</span>
        </button>
      )}
    </div>
  );
}
