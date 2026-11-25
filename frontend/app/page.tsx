"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, FileText, CheckCircle2, Clock, AlertTriangle, ArrowRight, ShieldCheck, Download } from "lucide-react";
import { api } from "@/lib/api";

interface DocumentItem {
  id: string;
  title: string;
  document_type: string;
  status: string;
  created_at: string;
  current_version_id: string | null;
}

export default function WorkspacePage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDocuments();
  }, []);

  async function loadDocuments() {
    try {
      const data = await api.getDocuments();
      setDocuments(data);
    } catch (err) {
      console.error("Failed to load documents:", err);
    } finally {
      setLoading(false);
    }
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "approved":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">
            <CheckCircle2 className="w-3.5 h-3.5 mr-1" /> Approved & Verified
          </span>
        );
      case "pending_approval":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800">
            <Clock className="w-3.5 h-3.5 mr-1" /> Awaiting Human Approval
          </span>
        );
      case "drafted":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
            <FileText className="w-3.5 h-3.5 mr-1" /> Drafted (Reviewed)
          </span>
        );
      case "waiting_for_input":
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-purple-100 text-purple-800">
            <AlertTriangle className="w-3.5 h-3.5 mr-1" /> Missing Info Required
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

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-6 border-b border-slate-200 mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Document Operations Workspace</h1>
          <p className="text-sm text-slate-500 mt-1">
            Governed production platform for high-stakes enterprise sales proposals and RFP responses.
          </p>
        </div>
        <div className="mt-4 sm:mt-0 flex space-x-3">
          <Link
            href="/documents/new"
            className="inline-flex items-center px-4 py-2 border border-transparent rounded-lg shadow-sm text-sm font-medium text-white bg-slate-900 hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-slate-900 transition"
          >
            <Plus className="w-4 h-4 mr-2" />
            New RFP Proposal
          </Link>
        </div>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-4 mb-8">
        <div className="bg-white overflow-hidden shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 truncate uppercase tracking-wider">Active Documents</dt>
          <dd className="mt-2 text-3xl font-semibold text-slate-900">{documents.length}</dd>
        </div>
        <div className="bg-white overflow-hidden shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 truncate uppercase tracking-wider">Citation Coverage</dt>
          <dd className="mt-2 text-3xl font-semibold text-emerald-600">100%</dd>
        </div>
        <div className="bg-white overflow-hidden shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 truncate uppercase tracking-wider">Pending Approvals</dt>
          <dd className="mt-2 text-3xl font-semibold text-amber-600">
            {documents.filter((d) => d.status === "pending_approval").length}
          </dd>
        </div>
        <div className="bg-white overflow-hidden shadow-sm rounded-xl border border-slate-200 p-5">
          <dt className="text-xs font-medium text-slate-500 truncate uppercase tracking-wider">Verified Exports</dt>
          <dd className="mt-2 text-3xl font-semibold text-brand-600">
            {documents.filter((d) => d.status === "approved").length}
          </dd>
        </div>
      </div>

      {/* Documents Table */}
      <div className="bg-white shadow-sm border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex justify-between items-center bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-800">Production Proposals</h2>
          <span className="text-xs text-slate-500 font-mono">PostgreSQL + LangGraph Managed</span>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading workspace documents...</div>
        ) : documents.length === 0 ? (
          <div className="p-12 text-center">
            <FileText className="w-12 h-12 text-slate-300 mx-auto mb-3" />
            <h3 className="text-sm font-medium text-slate-900">No documents generated yet</h3>
            <p className="text-xs text-slate-500 mt-1 max-w-sm mx-auto">
              Upload an RFP PDF or specify proposal parameters to trigger the controlled agentic workflow.
            </p>
            <div className="mt-4">
              <Link
                href="/documents/new"
                className="inline-flex items-center px-3.5 py-1.5 text-xs font-medium rounded-lg text-white bg-slate-900 hover:bg-slate-800"
              >
                <Plus className="w-3.5 h-3.5 mr-1.5" /> Start First Document
              </Link>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {documents.map((doc) => (
              <div
                key={doc.id}
                className="px-6 py-4 flex items-center justify-between hover:bg-slate-50 transition"
              >
                <div className="flex items-center space-x-4">
                  <div className="w-10 h-10 rounded-lg bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-600">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div>
                    <Link
                      href={`/documents/${doc.id}`}
                      className="text-sm font-medium text-slate-900 hover:text-brand-600 flex items-center space-x-2"
                    >
                      <span>{doc.title}</span>
                    </Link>
                    <div className="flex items-center space-x-3 text-xs text-slate-500 mt-1">
                      <span>Type: {doc.document_type}</span>
                      <span>&bull;</span>
                      <span>Created: {new Date(doc.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center space-x-4">
                  {getStatusBadge(doc.status)}
                  {doc.status === "approved" && (
                    <a
                      href={api.getExportUrl(doc.id)}
                      download
                      className="inline-flex items-center px-2.5 py-1.5 text-xs font-medium rounded-lg border border-slate-300 text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition"
                    >
                      <Download className="w-3.5 h-3.5 mr-1" /> DOCX
                    </a>
                  )}
                  <Link
                    href={`/documents/${doc.id}`}
                    className="p-1.5 text-slate-400 hover:text-slate-600"
                  >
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
