"use client";

import { useEffect, useState } from "react";
import { Database, UploadCloud, CheckCircle2, ShieldCheck, FileText } from "lucide-react";
import { api } from "@/lib/api";

export default function KnowledgeBasePage() {
  const [sources, setSources] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    loadSources();
  }, []);

  async function loadSources() {
    try {
      const data = await api.getKnowledgeSources();
      setSources(data);
    } catch (err) {
      console.error("Failed to load knowledge sources:", err);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!title || !file) return;

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("title", title);
      formData.append("file", file);
      formData.append("access_level", "organization");

      await api.uploadKnowledgeSource(formData);
      setTitle("");
      setFile(null);
      await loadSources();
    } catch (err: any) {
      alert(err.message || "Failed to upload knowledge source");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Company Knowledge Base</h1>
        <p className="text-sm text-slate-500 mt-1">
          Approved source repository. Only chunks from these verified documents can be cited in generated proposals.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
        {/* Upload Form */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm h-fit">
          <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider mb-4 flex items-center">
            <UploadCloud className="w-4 h-4 mr-2 text-brand-600" />
            Ingest Knowledge Document
          </h2>
          <form onSubmit={handleUpload} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Document Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Platform SLA & Availability Commitment"
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-slate-900"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">File (PDF, DOCX, TXT)</label>
              <input
                type="file"
                required
                accept=".pdf,.docx,.doc,.txt"
                onChange={(e) => setFile(e.target.files ? e.target.files[0] : null)}
                className="w-full text-xs text-slate-500 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200 cursor-pointer"
              />
            </div>
            <button
              type="submit"
              disabled={uploading}
              className="w-full py-2 px-4 rounded-lg text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 disabled:opacity-50 transition shadow"
            >
              {uploading ? "Chunking & Embedding..." : "Ingest & Index"}
            </button>
          </form>
        </div>

        {/* Sources List */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex justify-between items-center bg-slate-50">
            <h2 className="text-sm font-semibold text-slate-800">Approved Knowledge Sources</h2>
            <span className="text-xs text-slate-500 font-mono">{sources.length} Indexed Assets</span>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading knowledge assets...</div>
          ) : sources.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-400">
              No knowledge sources ingested yet. Upload your company whitepapers, SLAs, or case studies.
            </div>
          ) : (
            <div className="divide-y divide-slate-200">
              {sources.map((src) => (
                <div key={src.id} className="p-5 flex items-center justify-between hover:bg-slate-50 transition">
                  <div className="flex items-center space-x-3">
                    <div className="w-9 h-9 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center justify-center">
                      <FileText className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-sm font-bold text-slate-900">{src.title}</div>
                      <div className="text-xs text-slate-500 flex items-center space-x-2 mt-0.5">
                        <span className="uppercase font-mono">{src.source_type}</span>
                        <span>&bull;</span>
                        <span>{src.chunks?.length || 0} chunks</span>
                        <span>&bull;</span>
                        <span className="font-mono text-[11px] text-slate-400">
                          {src.content_hash.slice(0, 12)}...
                        </span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                      <CheckCircle2 className="w-3.5 h-3.5 mr-1" /> Approved
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
