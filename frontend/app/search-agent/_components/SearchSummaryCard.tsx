"use client";
import { inr, localisePrices } from "@/lib/money";


import { AlertCircle, CheckCircle2, Tag, XCircle } from "lucide-react";
import { SearchAgentResponse } from "@/lib/api";

interface Props {
  response: SearchAgentResponse;
}

function getVerdictBadge(response: SearchAgentResponse) {
  switch (response.availability_verdict) {
    case "available":
      return {
        label: `AVAILABLE (${response.exact_count} exact match)`,
        className: "bg-emerald-100 text-emerald-800",
        Icon: CheckCircle2,
      };
    case "partial_match":
      return {
        label: `PARTIAL MATCH (${response.partial_count} close option)`,
        className: "bg-amber-100 text-amber-800",
        Icon: AlertCircle,
      };
    case "clarification_needed":
      return {
        label: "CLARIFICATION NEEDED",
        className: "bg-purple-100 text-purple-800",
        Icon: AlertCircle,
      };
    default:
      return {
        label: `NOT AVAILABLE (${response.availability_verdict.toUpperCase()})`,
        className: "bg-red-100 text-red-800",
        Icon: XCircle,
      };
  }
}

function getExtractedFilters(parsedQuery: Record<string, any>) {
  const hiddenKeys = new Set(["needs_clarification", "clarifying_question"]);
  return Object.entries(parsedQuery || {}).filter(([key, value]) => {
    if (hiddenKeys.has(key)) return false;
    if (value === null || value === undefined || value === false) return false;
    if (Array.isArray(value) && value.length === 0) return false;
    return true;
  });
}

export function SearchSummaryCard({ response }: Props) {
  const { label, className, Icon } = getVerdictBadge(response);
  const filters = getExtractedFilters(response.parsed_query);

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <span className={`inline-flex items-center space-x-1.5 px-3 py-1 rounded-full text-xs font-extrabold ${className}`}>
          <Icon className="w-4 h-4" />
          <span>{label}</span>
        </span>
        <span className="text-xs text-slate-500 font-mono">
          Checked {response.total_catalog_checked} SKUs &bull; Thread {response.thread_id}
        </span>
      </div>

      <p className="whitespace-pre-line text-sm text-slate-900 leading-relaxed font-medium bg-slate-50 p-4 rounded-xl border border-slate-200">
        {localisePrices(response.reply)}
      </p>

      {filters.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 flex items-center space-x-1">
            <Tag className="w-3.5 h-3.5 text-amber-600" />
            <span>Agent Extracted Requirements</span>
          </p>
          <div className="flex flex-wrap gap-2">
            {filters.map(([key, val]) => (
              <span key={key} className="px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-800">
                <strong className="text-slate-500 uppercase text-[10px] mr-1">{key}:</strong>
                <span className="font-semibold">
                  {key.endsWith("_price") ? inr(Number(val)) : Array.isArray(val) ? val.join(", ") : String(val)}
                </span>
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
