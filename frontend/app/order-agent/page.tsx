"use client";
import { localisePrices } from "@/lib/money";

import { inr } from "@/lib/money";


import { FormEvent, useState } from "react";
import Link from "next/link";
import { CheckCircle2, PackageSearch, Sparkles, Truck, XCircle } from "lucide-react";
import { api, OrderAgentResponse } from "@/lib/api";

const SAMPLE_QUERIES = [
  "Track order ORD-2026-1003",
  "Where is ORD-2026-1001 right now?",
  "List my recent orders",
  "Cancel order ORD-2026-1004 because I ordered the wrong item",
];

export default function OrderAgentPage() {
  const [query, setQuery] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<OrderAgentResponse | null>(null);

  async function runOrderQuery(inputText: string, confirm?: boolean | null) {
    if (!inputText.trim() || loading) return;
    setLoading(true);
    setError(null);
    setQuery(inputText);

    try {
      const canResume =
        response?.status === "awaiting_clarification" || response?.status === "awaiting_confirmation";
      const res = await api.orderAgent({
        query: inputText.trim(),
        thread_id: canResume ? threadId : null,
        confirm: confirm ?? null,
      });
      setResponse(res);
      setThreadId(res.thread_id);
    } catch (err: any) {
      setError(err.message || "Order agent failed to respond");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    runOrderQuery(query);
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="bg-slate-950 text-white rounded-2xl p-6 sm:p-8 shadow-md space-y-5">
        <div className="space-y-1">
          <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-400/15 border border-amber-400/30 text-amber-300 text-[11px] font-bold">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Agent #2 — LangGraph Order Tracking &amp; Cancellation Agent</span>
          </span>
          <h1 className="text-2xl sm:text-3xl font-black tracking-tight">
            Order Tracking &amp; Cancellation Assistant
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
            Track live shipments, list recent orders, or request cancellation (with LangGraph human confirmation &amp; automatic stock restoration).
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <PackageSearch className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Track ORD-2026-1003 or Cancel order ORD-2026-1004"
              className="w-full pl-10 pr-4 py-3 rounded-xl bg-white text-slate-900 text-sm outline-none focus:ring-2 focus:ring-amber-400"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3 rounded-xl bg-amber-400 hover:bg-amber-500 disabled:opacity-50 text-slate-950 font-black text-sm transition shrink-0"
          >
            {loading ? "Checking Order..." : "Ask Order Agent"}
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUERIES.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => runOrderQuery(sq)}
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
        <div className="space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="px-3 py-1 rounded-full bg-slate-100 text-slate-800 text-xs font-bold uppercase">
                Status: {response.status} &bull; Action: {response.action_taken}
              </span>
              <span className="text-xs text-slate-500 font-mono">Thread {response.thread_id}</span>
            </div>

            <p className="text-sm text-slate-900 font-medium bg-slate-50 p-4 rounded-xl border border-slate-200">
              {localisePrices(response.reply)}
            </p>

            {response.status === "awaiting_confirmation" && (
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => runOrderQuery("confirm cancel", true)}
                  className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-bold"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Confirm Cancellation</span>
                </button>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => runOrderQuery("no keep order", false)}
                  className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-800 text-xs font-bold"
                >
                  <XCircle className="w-4 h-4" />
                  <span>Keep Order</span>
                </button>
              </div>
            )}
          </div>

          {response.order && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-black text-slate-900">{response.order.order_number}</h2>
                  <p className="text-xs text-slate-500">
                    {response.order.carrier} &bull; Tracking: {response.order.tracking_number} &bull; ETA:{" "}
                    {response.order.estimated_delivery}
                  </p>
                </div>
                <div className="text-right">
                  <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold uppercase">
                    {response.order.status}
                  </span>
                  <p className="text-sm font-black text-slate-900 mt-1">
                    {inr(Number(response.order.total_amount))} ({response.order.payment_status})
                  </p>
                </div>
              </div>

              {response.order.tracking_events && response.order.tracking_events.length > 0 && (
                <div className="space-y-2 border-t border-slate-100 pt-3">
                  <p className="text-xs font-bold text-slate-600 flex items-center space-x-1">
                    <Truck className="w-4 h-4 text-emerald-600" />
                    <span>Tracking Timeline</span>
                  </p>
                  {response.order.tracking_events.map((ev: any, idx: number) => (
                    <div key={idx} className="text-xs bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                      <span className="font-bold text-slate-900">{ev.title}</span> &bull;{" "}
                      <span className="text-slate-600">{ev.location}</span>
                      <p className="text-slate-500 mt-0.5">{ev.detail}</p>
                    </div>
                  ))}
                </div>
              )}

              <Link href="/orders" className="inline-block text-xs font-bold text-amber-700 hover:underline">
                Open Full Orders Portal &rarr;
              </Link>
            </div>
          )}

          {response.orders && response.orders.length > 0 && !response.order && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {response.orders.map((ord: any) => (
                <div key={ord.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex items-center justify-between">
                  <div>
                    <p className="font-bold text-slate-900 text-sm">{ord.order_number}</p>
                    <p className="text-xs text-slate-500">
                      Status: <strong className="uppercase">{ord.status}</strong> &bull; {inr(Number(ord.total_amount))}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => runOrderQuery(`Track ${ord.order_number}`)}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-bold hover:bg-slate-800"
                  >
                    Track
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
