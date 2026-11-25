"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { UploadCloud, FileText, Sparkles, ArrowRight, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";

export default function NewDocumentPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"rfp" | "scratch">("rfp");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [brief, setBrief] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) {
      setError("Please provide a proposal title.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append("title", title);
      formData.append("document_type", "proposal");
      formData.append("input_mode", mode);

      if (mode === "rfp" && file) {
        formData.append("file", file);
      } else if (brief) {
        formData.append("raw_text", brief);
      }

      // Step 1: Create Document
      const doc = await api.createDocument(formData);

      // Step 2: Trigger Controlled LangGraph Workflow
      await api.startWorkflow(doc.id, {
        request: mode === "rfp" ? "Extract RFP requirements and draft proposal" : brief,
        input_mode: mode,
      });

      // Step 3: Navigate to Document Inspection & Governance view
      router.push(`/documents/${doc.id}`);
    } catch (err: any) {
      console.error(err);
      setError(err.message || "Failed to initiate document generation.");
      setLoading(false);
    }
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Initiate RFP Proposal Production</h1>
        <p className="text-sm text-slate-500 mt-1">
          Every generated claim is verified against approved knowledge chunks before human sign-off.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-8">
        <button
          type="button"
          onClick={() => setMode("rfp")}
          className={`p-5 rounded-xl border text-left transition flex flex-col justify-between ${
            mode === "rfp"
              ? "border-slate-900 bg-slate-50 ring-2 ring-slate-900"
              : "border-slate-200 bg-white hover:border-slate-300"
          }`}
        >
          <div>
            <UploadCloud className="w-6 h-6 text-slate-900 mb-2" />
            <h3 className="text-sm font-semibold text-slate-900">RFP Document Ingestion</h3>
            <p className="text-xs text-slate-500 mt-1">
              Upload client RFP PDF/DOCX. Autonomous requirement extraction with prompt-injection defense.
            </p>
          </div>
          <span className="text-[11px] font-semibold text-brand-600 mt-3 flex items-center">
            Standard Enterprise Flow <ArrowRight className="w-3 h-3 ml-1" />
          </span>
        </button>

        <button
          type="button"
          onClick={() => setMode("scratch")}
          className={`p-5 rounded-xl border text-left transition flex flex-col justify-between ${
            mode === "scratch"
              ? "border-slate-900 bg-slate-50 ring-2 ring-slate-900"
              : "border-slate-200 bg-white hover:border-slate-300"
          }`}
        >
          <div>
            <Sparkles className="w-6 h-6 text-slate-900 mb-2" />
            <h3 className="text-sm font-semibold text-slate-900">Proposal From Scratch</h3>
            <p className="text-xs text-slate-500 mt-1">
              Specify client context and desired scope directly. Grounded in approved company whitepapers.
            </p>
          </div>
          <span className="text-[11px] font-semibold text-brand-600 mt-3 flex items-center">
            Direct Brief Flow <ArrowRight className="w-3 h-3 ml-1" />
          </span>
        </button>
      </div>

      <form onSubmit={handleSubmit} className="bg-white p-8 rounded-xl border border-slate-200 shadow-sm space-y-6">
        {error && (
          <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 flex items-center">
            <ShieldAlert className="w-4 h-4 mr-2 flex-shrink-0 text-red-500" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
            Proposal Title
          </label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Acme Corp — Enterprise Platform Modernization Proposal"
            className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:ring-2 focus:ring-slate-900 focus:outline-none"
          />
        </div>

        {mode === "rfp" ? (
          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
              Upload Client RFP (PDF or DOCX)
            </label>
            <div className="border-2 border-dashed border-slate-300 rounded-xl p-8 text-center hover:bg-slate-50 transition cursor-pointer">
              <input
                type="file"
                accept=".pdf,.docx,.doc,.txt"
                onChange={(e) => setFile(e.target.files ? e.target.files[0] : null)}
                className="hidden"
                id="file-upload"
              />
              <label htmlFor="file-upload" className="cursor-pointer">
                <UploadCloud className="w-10 h-10 text-slate-400 mx-auto mb-2" />
                <span className="text-sm font-medium text-slate-700 block">
                  {file ? file.name : "Click to select RFP document"}
                </span>
                <span className="text-xs text-slate-400 mt-1 block">
                  Supports PDF and DOCX up to 25MB (Isolated parsing)
                </span>
              </label>
            </div>
          </div>
        ) : (
          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
              Proposal Requirements & Brief
            </label>
            <textarea
              rows={5}
              value={brief}
              onChange={(e) => setBrief(e.target.value)}
              placeholder="Describe client requirements, target deliverables, scope, and technical constraints..."
              className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:ring-2 focus:ring-slate-900 focus:outline-none"
            />
          </div>
        )}

        <div className="pt-4 border-t border-slate-200 flex justify-end space-x-3">
          <button
            type="button"
            onClick={() => router.back()}
            className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading}
            className="px-5 py-2 rounded-lg text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-50 shadow"
          >
            {loading ? "Initializing LangGraph Pipeline..." : "Launch Controlled Workflow"}
          </button>
        </div>
      </form>
    </div>
  );
}
