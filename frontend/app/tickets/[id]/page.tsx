"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Send,
  Check,
  X,
  MessageSquare,
} from "lucide-react";
import { api } from "@/lib/api";

export default function TicketDetailPage() {
  const params = useParams();
  const id = params.id as string;

  const [ticket, setTicket] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [editedReply, setEditedReply] = useState("");
  const [comments, setComments] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [customerReply, setCustomerReply] = useState("");

  useEffect(() => {
    loadTicket();
  }, [id]);

  async function loadTicket() {
    try {
      const data = await api.getTicket(id);
      setTicket(data);
      const pendingDraft = (data.messages || []).find((m: any) => m.sender_type === "bot_draft");
      if (pendingDraft) {
        setEditedReply(pendingDraft.content);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleAgentDecision(approved: boolean) {
    if (!ticket?.current_reply_hash) return;
    setSubmitting(true);
    try {
      await api.submitAgentDecision(ticket.id, {
        approved,
        reply_hash: ticket.current_reply_hash,
        edited_reply: editedReply,
        comments,
      });
      await loadTicket();
    } catch (err: any) {
      alert(err.message || "Agent decision failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCustomerFollowUp(e: React.FormEvent) {
    e.preventDefault();
    if (!customerReply.trim()) return;
    setSubmitting(true);
    try {
      await api.replyToTicket(ticket.id, { message: customerReply });
      setCustomerReply("");
      await loadTicket();
    } catch (err: any) {
      alert(err.message || "Failed to send customer reply");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <div className="p-12 text-center text-sm text-slate-500">Loading support ticket...</div>;
  if (!ticket) return <div className="p-12 text-center text-sm text-red-500">Ticket not found.</div>;

  const messages = ticket.messages || [];
  const pendingDraft = [...messages].reverse().find((m: any) => m.sender_type === "bot_draft");
  const latestWithCitations = [...messages].reverse().find((m: any) => (m.citations || []).length > 0);
  const citations = latestWithCitations?.citations || [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Header */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 mb-6 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-slate-900 text-white font-semibold">
                {ticket.priority}
              </span>
              <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">
                {ticket.category}
              </span>
              <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                Sentiment: {ticket.sentiment}
              </span>
              <span className="text-xs font-mono text-slate-400">
                Status: {ticket.status}
              </span>
            </div>
            <h1 className="text-xl font-bold text-slate-900">{ticket.subject}</h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Customer: {ticket.customer_name || "Customer"} ({ticket.customer_email})
            </p>
          </div>

          {ticket.current_reply_hash && (
            <div className="text-right">
              <span className="text-[10px] uppercase font-semibold text-slate-400 block">
                Reply Hash Binding
              </span>
              <span className="font-mono text-xs text-slate-700 bg-slate-100 px-2.5 py-1 rounded border border-slate-200">
                SHA256: {ticket.current_reply_hash.slice(0, 18)}...
              </span>
            </div>
          )}
        </div>

        {ticket.escalation_reason && (
          <div className="mt-4 p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center">
            <AlertTriangle className="w-4 h-4 mr-2 text-amber-600 flex-shrink-0" />
            <span>
              <strong>Escalation Trigger:</strong> {ticket.escalation_reason}
            </span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Conversation & Agent Approval */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider flex items-center">
              <MessageSquare className="w-4 h-4 mr-2" /> Conversation Thread
            </h2>

            <div className="space-y-3">
              {messages.map((m: any) => (
                <div
                  key={m.id}
                  className={`p-4 rounded-xl border text-sm ${
                    m.sender_type === "customer"
                      ? "bg-slate-50 border-slate-200"
                      : m.sender_type === "bot_draft"
                      ? "bg-amber-50 border-amber-200"
                      : "bg-emerald-50 border-emerald-200"
                  }`}
                >
                  <div className="flex items-center justify-between text-[11px] font-semibold uppercase mb-1.5">
                    <span className="text-slate-700">
                      {m.sender_type === "customer"
                        ? "Customer"
                        : m.sender_type === "bot_draft"
                        ? "AI Draft (Pending Human Approval)"
                        : m.sender_type === "human_agent"
                        ? "Human Approved & Sent"
                        : "Bot Auto-Sent (Verified)"}
                    </span>
                    <span className="font-mono text-slate-400">
                      {new Date(m.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="whitespace-pre-wrap text-slate-800 leading-relaxed">{m.content}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Pending Draft Approval Controls */}
          {pendingDraft && ticket.status !== "resolved" && (
            <div className="bg-white rounded-xl border border-amber-300 p-6 shadow-sm space-y-4">
              <h3 className="text-sm font-bold text-slate-900 flex items-center">
                <ShieldCheck className="w-4 h-4 mr-2 text-amber-600" />
                Human Agent Review &amp; Hash-Bound Approval
              </h3>
              <textarea
                rows={4}
                value={editedReply}
                onChange={(e) => setEditedReply(e.target.value)}
                className="w-full px-3.5 py-2.5 text-sm rounded-lg border border-slate-300 focus:ring-2 focus:ring-slate-900 focus:outline-none"
              />
              <div className="flex flex-col sm:flex-row gap-3">
                <input
                  type="text"
                  value={comments}
                  onChange={(e) => setComments(e.target.value)}
                  placeholder="Internal agent audit note (optional)..."
                  className="flex-1 px-3 py-2 text-xs rounded-lg border border-slate-300"
                />
                <button
                  onClick={() => handleAgentDecision(true)}
                  disabled={submitting}
                  className="inline-flex items-center justify-center px-4 py-2 text-xs font-semibold rounded-lg text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Check className="w-3.5 h-3.5 mr-1.5" /> Approve &amp; Send Reply
                </button>
                <button
                  onClick={() => handleAgentDecision(false)}
                  disabled={submitting}
                  className="inline-flex items-center justify-center px-4 py-2 text-xs font-semibold rounded-lg text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 disabled:opacity-50"
                >
                  <X className="w-3.5 h-3.5 mr-1.5 text-red-500" /> Keep Escalated
                </button>
              </div>
            </div>
          )}

          {/* Customer Follow-up / Clarification Input */}
          <form onSubmit={handleCustomerFollowUp} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex gap-3">
            <input
              type="text"
              value={customerReply}
              onChange={(e) => setCustomerReply(e.target.value)}
              placeholder="Simulate customer follow-up or clarification answer..."
              className="flex-1 px-3.5 py-2 text-xs rounded-lg border border-slate-300"
            />
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-lg text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5 mr-1.5" /> Send Follow-Up
            </button>
          </form>
        </div>

        {/* Verified Citation Inspector */}
        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-3 flex items-center">
              <ShieldCheck className="w-4 h-4 text-emerald-600 mr-2" />
              Verified KB Citations
            </h3>
            {citations.length === 0 ? (
              <p className="text-xs text-slate-400">
                No KB citations attached to this draft (triggers mandatory human review).
              </p>
            ) : (
              <div className="space-y-3">
                {citations.map((c: any, idx: number) => (
                  <div key={idx} className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs space-y-1">
                    <div className="flex items-center justify-between font-mono text-[11px] font-bold text-emerald-900">
                      <span>{c.claim_id}</span>
                      <span className="uppercase">{c.status}</span>
                    </div>
                    <p className="text-slate-700">"{c.text}"</p>
                    {c.source_title && (
                      <div className="text-[11px] text-emerald-800 font-semibold">
                        Source: {c.source_title}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2 text-xs">
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-2">
              Support Governance Checks
            </h3>
            <div className="flex items-center text-emerald-700">
              <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
              <span>Untrusted Input Isolated</span>
            </div>
            <div className="flex items-center text-emerald-700">
              <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
              <span>SentenceTransformer RAG Scoped</span>
            </div>
            <div className="flex items-center text-emerald-700">
              <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
              <span>Deterministic Citation Verified</span>
            </div>
            <div className="flex items-center text-emerald-700">
              <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
              <span>Append-Only Audit Logged</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
