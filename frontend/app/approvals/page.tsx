"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck, Check, X, Clock, FileText, ArrowRight, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [decidingId, setDecidingId] = useState<string | null>(null);
  const [comments, setComments] = useState("");
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  useEffect(() => {
    loadApprovals();
  }, []);

  async function loadApprovals() {
    try {
      const data = await api.getApprovals();
      setApprovals(data);
    } catch (err) {
      console.error("Failed to load approvals:", err);
    } finally {
      setLoading(false);
    }
  }

  async function handleDecision(approval: any, approved: boolean) {
    setDecidingId(approval.id);
    try {
      await api.recordApprovalDecision(approval.id, {
        approved,
        version_hash: approval.version_hash,
        comments,
      });
      setActionSuccess(
        approved
          ? `Version ${approval.version_hash.slice(0, 12)} approved! Document unlocked for DOCX export.`
          : `Document proposal rejected.`
      );
      setComments("");
      await loadApprovals();
    } catch (err: any) {
      alert(err.message || "Failed to submit approval decision");
    } finally {
      setDecidingId(null);
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Executive Approval Gate</h1>
        <p className="text-sm text-slate-500 mt-1">
          Authorized sign-off strictly bound to immutable document content hashes. No unapproved edits can be exported.
        </p>
      </div>

      {actionSuccess && (
        <div className="mb-6 p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center justify-between">
          <span>{actionSuccess}</span>
          <button onClick={() => setActionSuccess(null)} className="text-emerald-600 font-bold">
            Dismiss
          </button>
        </div>
      )}

      <div className="bg-white shadow-sm border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex justify-between items-center bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-800">Pending Review & Sign-Off</h2>
          <span className="text-xs text-slate-500 font-mono">Role: Authorized Approver</span>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Checking pending approvals...</div>
        ) : approvals.length === 0 ? (
          <div className="p-12 text-center">
            <ShieldCheck className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">No pending approvals</h3>
            <p className="text-xs text-slate-500 mt-1">
              All generated proposals have been reviewed and signed off.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {approvals.map((item) => (
              <div key={item.id} className="p-6 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div>
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                      <Clock className="w-3.5 h-3.5 mr-1" /> Pending Sign-off
                    </span>
                    <h3 className="text-base font-bold text-slate-900 mt-1.5">
                      Proposal Sign-off Request
                    </h3>
                    <div className="text-xs font-mono text-slate-500 mt-1">
                      Target Document ID: {item.document_id}
                    </div>
                  </div>

                  <div className="text-right">
                    <span className="text-[10px] uppercase font-semibold text-slate-400 block">
                      Cryptographic Content Binding
                    </span>
                    <span className="font-mono text-xs text-slate-700 bg-slate-100 px-2 py-1 rounded border border-slate-200">
                      SHA256: {item.version_hash.slice(0, 20)}...
                    </span>
                  </div>
                </div>

                <div className="bg-slate-50 p-4 rounded-lg border border-slate-200 text-xs text-slate-600">
                  <div className="font-semibold text-slate-800 mb-1">Human Accountability Checkpoint:</div>
                  Approving this request verifies that you have reviewed the claim citations and authorize exporting this exact version to the prospective client.
                </div>

                <div className="flex flex-col sm:flex-row items-center gap-3 pt-2">
                  <input
                    type="text"
                    value={comments}
                    onChange={(e) => setComments(e.target.value)}
                    placeholder="Approver audit comments (e.g. Verified SLA and commercial terms)..."
                    className="flex-1 px-3.5 py-2 text-xs rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-slate-900"
                  />
                  <div className="flex items-center space-x-2 w-full sm:w-auto">
                    <button
                      onClick={() => handleDecision(item, true)}
                      disabled={decidingId === item.id}
                      className="flex-1 sm:flex-initial inline-flex items-center justify-center px-4 py-2 text-xs font-semibold rounded-lg text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 transition"
                    >
                      <Check className="w-3.5 h-3.5 mr-1.5" /> Sign & Approve
                    </button>
                    <button
                      onClick={() => handleDecision(item, false)}
                      disabled={decidingId === item.id}
                      className="flex-1 sm:flex-initial inline-flex items-center justify-center px-4 py-2 text-xs font-semibold rounded-lg text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 disabled:opacity-50 transition"
                    >
                      <X className="w-3.5 h-3.5 mr-1.5 text-red-500" /> Reject
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
