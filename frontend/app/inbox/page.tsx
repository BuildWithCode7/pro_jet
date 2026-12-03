"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Inbox,
  Plus,
  CheckCircle2,
  Clock,
  AlertTriangle,
  ArrowRight,
  MessageSquare,
  ShieldAlert,
} from "lucide-react";
import { api } from "@/lib/api";

export default function SupportInboxPage() {
  const [tickets, setTickets] = useState<any[]>([]);
  const [analytics, setAnalytics] = useState<any>(null);
  const [filter, setFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadInbox();
  }, [filter]);

  async function loadInbox() {
    setLoading(true);
    try {
      const [tData, aData] = await Promise.all([
        api.getTickets(filter !== "all" ? { status: filter } : undefined),
        api.getSupportAnalytics(),
      ]);
      setTickets(tData);
      setAnalytics(aData);
    } catch (err) {
      console.error("Failed to load support inbox:", err);
    } finally {
      setLoading(false);
    }
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "resolved":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">
            <CheckCircle2 className="w-3.5 h-3.5 mr-1" /> Resolved
          </span>
        );
      case "escalated":
      case "pending_agent_review":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800">
            <ShieldAlert className="w-3.5 h-3.5 mr-1" /> Agent Review Needed
          </span>
        );
      case "awaiting_clarification":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800">
            <Clock className="w-3.5 h-3.5 mr-1" /> Awaiting Customer
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-800">
            {status}
          </span>
        );
    }
  };

  const getPriorityBadge = (priority: string) => {
    const map: Record<string, string> = {
      urgent: "bg-red-100 text-red-800 border-red-200",
      high: "bg-orange-100 text-orange-800 border-orange-200",
      medium: "bg-blue-50 text-blue-700 border-blue-200",
      low: "bg-slate-100 text-slate-600 border-slate-200",
    };
    return (
      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${map[priority] || map.medium}`}>
        {priority}
      </span>
    );
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-6 border-b border-slate-200 mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Agent Support Inbox</h1>
          <p className="text-sm text-slate-500 mt-1">
            Triage, review grounded bot drafts, verify KB citations, and approve escalated replies.
          </p>
        </div>
        <div className="mt-4 sm:mt-0 flex space-x-3">
          <Link
            href="/chat"
            className="inline-flex items-center px-4 py-2 border border-slate-300 rounded-lg shadow-sm text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 transition"
          >
            <MessageSquare className="w-4 h-4 mr-2" />
            Customer Chat Portal
          </Link>
          <Link
            href="/tickets/new"
            className="inline-flex items-center px-4 py-2 border border-transparent rounded-lg shadow-sm text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 transition"
          >
            <Plus className="w-4 h-4 mr-2" />
            New Support Ticket
          </Link>
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-4 mb-8">
        <div className="bg-white shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 uppercase tracking-wider">Total Tickets</dt>
          <dd className="mt-2 text-3xl font-semibold text-slate-900">{analytics?.total_tickets ?? 0}</dd>
        </div>
        <div className="bg-white shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 uppercase tracking-wider">Auto-Resolved (Verified)</dt>
          <dd className="mt-2 text-3xl font-semibold text-emerald-600">{analytics?.auto_resolved ?? 0}</dd>
        </div>
        <div className="bg-white shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 uppercase tracking-wider">Escalated / Agent Queue</dt>
          <dd className="mt-2 text-3xl font-semibold text-amber-600">{analytics?.escalated_or_pending ?? 0}</dd>
        </div>
        <div className="bg-white shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 uppercase tracking-wider">Awaiting Clarification</dt>
          <dd className="mt-2 text-3xl font-semibold text-purple-600">{analytics?.awaiting_clarification ?? 0}</dd>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap gap-2 mb-4">
        {[
          { key: "all", label: "All Tickets" },
          { key: "escalated", label: "Escalated" },
          { key: "pending_agent_review", label: "Pending Review" },
          { key: "awaiting_clarification", label: "Awaiting Customer" },
          { key: "resolved", label: "Resolved" },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setFilter(tab.key)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
              filter === tab.key
                ? "bg-slate-900 text-white border-slate-900"
                : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tickets List */}
      <div className="bg-white shadow-sm border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex justify-between items-center bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-800">Support Queue</h2>
          <span className="text-xs text-slate-500 font-mono">LangGraph Triage &amp; Hash-Bound Approval</span>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading support tickets...</div>
        ) : tickets.length === 0 ? (
          <div className="p-12 text-center">
            <Inbox className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">No support tickets found</h3>
            <p className="text-xs text-slate-500 mt-1 max-w-sm mx-auto">
              Upload support docs in Knowledge Base, then start a conversation in Live Chat or submit a ticket.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {tickets.map((t) => (
              <div key={t.id} className="px-6 py-4 flex items-center justify-between hover:bg-slate-50 transition">
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    {getPriorityBadge(t.priority)}
                    <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                      {t.category}
                    </span>
                    <Link
                      href={`/tickets/${t.id}`}
                      className="text-sm font-semibold text-slate-900 hover:text-brand-600"
                    >
                      {t.subject}
                    </Link>
                  </div>
                  <div className="text-xs text-slate-500 flex items-center space-x-2">
                    <span>{t.customer_email}</span>
                    <span>&bull;</span>
                    <span>Sentiment: {t.sentiment}</span>
                    <span>&bull;</span>
                    <span>{new Date(t.created_at).toLocaleString()}</span>
                  </div>
                </div>

                <div className="flex items-center space-x-3">
                  {getStatusBadge(t.status)}
                  <Link href={`/tickets/${t.id}`} className="p-1.5 text-slate-400 hover:text-slate-700">
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
