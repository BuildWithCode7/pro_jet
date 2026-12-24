"use client";
import { localisePrices } from "@/lib/money";

import { inr } from "@/lib/money";


import { FormEvent, useState } from "react";
import { CheckCircle2, RotateCcw, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { api, ReturnAgentResponse } from "@/lib/api";

const SAMPLE_QUERIES = [
  "Check return eligibility for order ORD-2026-1002",
  "What is ShopSphere's return and refund policy?",
  "Start a replacement for ORD-2026-1002 because wrong size",
  "Can I return order ORD-2026-1003?",
];

export default function ReturnsAgentPage() {
  const [query, setQuery] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<ReturnAgentResponse | null>(null);

  async function runReturnQuery(inputText: string, confirm?: boolean | null) {
    if (!inputText.trim() || loading) return;
    setLoading(true);
    setError(null);
    setQuery(inputText);

    try {
      const canResume =
        response?.status === "awaiting_clarification" || response?.status === "awaiting_confirmation";
      const res = await api.returnsAgent({
        query: inputText.trim(),
        thread_id: canResume ? threadId : null,
        confirm: confirm ?? null,
      });
      setResponse(res);
      setThreadId(res.thread_id);
    } catch (err: any) {
      setError(err.message || "Returns agent failed to respond");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    runReturnQuery(query);
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="bg-slate-950 text-white rounded-2xl p-6 sm:p-8 shadow-md space-y-5">
        <div className="space-y-1">
          <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-amber-400/15 border border-amber-400/30 text-amber-300 text-[11px] font-bold">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Agent #3 — LangGraph Returns &amp; Refund Policy Agent</span>
          </span>
          <h1 className="text-2xl sm:text-3xl font-black tracking-tight">
            Returns Eligibility &amp; Refund Policy Assistant
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
            Check return windows, review refund timelines, or initiate refund/replacement requests with human confirmation.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <RotateCcw className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Check return eligibility for ORD-2026-1002 or ask return policy"
              className="w-full pl-10 pr-4 py-3 rounded-xl bg-white text-slate-900 text-sm outline-none focus:ring-2 focus:ring-amber-400"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3 rounded-xl bg-amber-400 hover:bg-amber-500 disabled:opacity-50 text-slate-950 font-black text-sm transition shrink-0"
          >
            {loading ? "Checking Policy..." : "Ask Returns Agent"}
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUERIES.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => runReturnQuery(sq)}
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
                Status: {response.status} &bull; Eligibility: {response.eligibility_status}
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
                  onClick={() => runReturnQuery("confirm return", true)}
                  className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Confirm Return Request</span>
                </button>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => runReturnQuery("no cancel return", false)}
                  className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-800 text-xs font-bold"
                >
                  <XCircle className="w-4 h-4" />
                  <span>Abort</span>
                </button>
              </div>
            )}
          </div>

          {response.return_record && (
            <div className="bg-emerald-50 rounded-2xl border border-emerald-200 p-5 space-y-2">
              <p className="text-sm font-black text-emerald-900">
                Return Request Filed: {response.return_record.order_number} (
                {response.return_record.resolution_type.toUpperCase()})
              </p>
              <p className="text-xs text-emerald-800">
                Status: <strong>{response.return_record.status}</strong> &bull; Refund Estimate:{" "}
                <strong>{inr(Number(response.return_record.refund_amount))}</strong> &bull; Reason:{" "}
                {response.return_record.reason}
              </p>
            </div>
          )}

          {response.policy_summary && Object.keys(response.policy_summary).length > 0 && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center space-x-1.5">
                <ShieldCheck className="w-4 h-4 text-blue-600" />
                <span>Policy &amp; Window Summary</span>
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs text-slate-700 pt-1">
                {response.policy_summary.standard_window_days && (
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                    <strong>Return Window:</strong> {response.policy_summary.standard_window_days}
                  </div>
                )}
                {response.policy_summary.pickup_sla && (
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                    <strong>Doorstep Pickup:</strong> {response.policy_summary.pickup_sla}
                  </div>
                )}
                {response.policy_summary.refund_timeline && (
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                    <strong>Refund Timeline:</strong> {response.policy_summary.refund_timeline}
                  </div>
                )}
                {response.policy_summary.replacement_option && (
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100">
                    <strong>Replacements:</strong> {response.policy_summary.replacement_option}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
