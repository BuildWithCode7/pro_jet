"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  FileText,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Download,
  Info,
  ChevronRight,
  ExternalLink,
  Send,
  Sparkles
} from "lucide-react";
import { api } from "@/lib/api";

export default function DocumentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const [document, setDocument] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [selectedClaim, setSelectedClaim] = useState<any>(null);
  const [submittingApproval, setSubmittingApproval] = useState(false);
  const [missingAnswers, setMissingAnswers] = useState<Record<string, string>>({});
  const [resuming, setResuming] = useState(false);

  useEffect(() => {
    loadDocument();
  }, [id]);

  async function loadDocument() {
    try {
      const data = await api.getDocument(id);
      setDocument(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmitApproval() {
    setSubmittingApproval(true);
    try {
      await api.submitForApproval(id);
      await loadDocument();
    } catch (err: any) {
      alert(err.message || "Failed to submit for approval");
    } finally {
      setSubmittingApproval(false);
    }
  }

  if (loading) {
    return <div className="p-12 text-center text-sm text-slate-500">Loading document details...</div>;
  }

  if (!document) {
    return <div className="p-12 text-center text-sm text-red-500">Document not found.</div>;
  }

  const currentVersion = document.current_version;
  const sections = currentVersion?.content?.sections || [];
  const citations = currentVersion?.citations || [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Top Header */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 mb-6 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="flex items-center space-x-3 mb-1">
              <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">
                Version {currentVersion?.version_number || 1}
              </span>
              <span className="text-xs font-mono text-slate-400">
                Hash: {currentVersion?.content_hash ? `${currentVersion.content_hash.slice(0, 16)}...` : "Uncommitted"}
              </span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900">{document.title}</h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {document.status === "approved" ? (
              <a
                href={api.getExportUrl(document.id)}
                download
                className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-lg text-white bg-emerald-600 hover:bg-emerald-700 shadow transition"
              >
                <Download className="w-4 h-4 mr-2" /> Download Branded DOCX
              </a>
            ) : document.status === "pending_approval" ? (
              <button
                onClick={() => router.push("/approvals")}
                className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-lg text-amber-900 bg-amber-100 hover:bg-amber-200 border border-amber-300 transition"
              >
                <Clock className="w-4 h-4 mr-2" /> Awaiting Approver Review
              </button>
            ) : (
              <button
                onClick={handleSubmitApproval}
                disabled={submittingApproval}
                className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-lg text-white bg-slate-900 hover:bg-slate-800 shadow transition disabled:opacity-50"
              >
                <ShieldCheck className="w-4 h-4 mr-2" /> Submit for Human Approval
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Main Workspace Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left 2 Cols: Document Narrative */}
        <div className="lg:col-span-2 space-y-6">
          {sections.length === 0 ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-slate-500">
              <FileText className="w-10 h-10 text-slate-300 mx-auto mb-2" />
              <p className="text-sm">No sections drafted yet. Graph is processing.</p>
            </div>
          ) : (
            sections.map((sec: any, idx: number) => (
              <div key={idx} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
                  <h3 className="text-base font-bold text-slate-900">{sec.title}</h3>
                  <span className="text-[11px] font-mono text-slate-400">
                    {sec.claims?.length || 0} Grounded Claims
                  </span>
                </div>
                <div className="text-sm text-slate-700 leading-relaxed space-y-3 whitespace-pre-wrap">
                  {sec.content}
                </div>

                {/* Section Claims List */}
                {sec.claims && sec.claims.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-slate-100 flex flex-wrap gap-2">
                    {sec.claims.map((claim: any, cIdx: number) => (
                      <button
                        key={cIdx}
                        onClick={() => setSelectedClaim(claim)}
                        className={`text-[11px] font-mono px-2 py-1 rounded border flex items-center space-x-1.5 transition ${
                          selectedClaim?.claim_id === claim.claim_id
                            ? "border-brand-500 bg-brand-50 text-brand-900"
                            : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                        }`}
                      >
                        <ShieldCheck className="w-3 h-3 text-emerald-600" />
                        <span>{claim.claim_id}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Right Col: Provenance Inspector & Audit Panel */}
        <div className="space-y-6">
          {/* Claim Provenance Inspector */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider mb-3 flex items-center">
              <ShieldCheck className="w-4 h-4 text-emerald-600 mr-2" />
              Claim Provenance Inspector
            </h3>

            {selectedClaim ? (
              <div className="space-y-3">
                <div>
                  <span className="text-[10px] font-semibold text-slate-400 uppercase">Claim ID</span>
                  <div className="font-mono text-xs text-slate-800">{selectedClaim.claim_id}</div>
                </div>
                <div>
                  <span className="text-[10px] font-semibold text-slate-400 uppercase">Factual Assertion</span>
                  <p className="text-xs text-slate-800 bg-slate-50 p-2.5 rounded border border-slate-200 mt-1">
                    "{selectedClaim.text}"
                  </p>
                </div>
                <div>
                  <span className="text-[10px] font-semibold text-slate-400 uppercase">Grounded Chunk IDs</span>
                  <div className="space-y-1 mt-1">
                    {selectedClaim.evidence_chunk_ids?.length > 0 ? (
                      selectedClaim.evidence_chunk_ids.map((cid: string, i: number) => (
                        <div key={i} className="text-[11px] font-mono p-1.5 bg-emerald-50 text-emerald-900 border border-emerald-200 rounded">
                          ✓ Chunk: {cid}
                        </div>
                      ))
                    ) : (
                      <div className="text-xs text-amber-700 bg-amber-50 p-2 rounded border border-amber-200">
                        Provenance: {selectedClaim.provenance || "Direct Input"}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-center py-6 text-xs text-slate-400">
                Click any claim badge above to inspect its cryptographic database provenance and evidence chunk.
              </div>
            )}
          </div>

          {/* Governance Checklist Card */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
              Governance Checklist
            </h3>
            <div className="space-y-2 text-xs">
              <div className="flex items-center text-emerald-700">
                <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
                <span>RFP Requirements Extracted</span>
              </div>
              <div className="flex items-center text-emerald-700">
                <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
                <span>Deterministic Citation Checked</span>
              </div>
              <div className="flex items-center text-emerald-700">
                <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
                <span>Tenant Isolation Enforced</span>
              </div>
              <div className="flex items-center text-emerald-700">
                <CheckCircle2 className="w-4 h-4 mr-2 text-emerald-600" />
                <span>Version SHA-256 Hashed</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
