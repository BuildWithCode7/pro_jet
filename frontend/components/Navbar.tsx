import Link from "next/link";
import { FileText, ShieldCheck, Database, LayoutTemplate, Layers } from "lucide-react";

export default function Navbar() {
  return (
    <header className="border-b border-slate-200 bg-white sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <Link href="/" className="flex items-center space-x-2 text-brand-900 font-bold text-lg tracking-tight">
            <div className="w-8 h-8 rounded-lg bg-brand-900 flex items-center justify-center text-white font-mono text-sm shadow">
              DO
            </div>
            <span>DocOps Platform</span>
          </Link>
          <span className="text-xs font-semibold px-2.5 py-0.5 rounded bg-emerald-100 text-emerald-800">
            Governed Agentic Monolith
          </span>
        </div>

        <nav className="flex items-center space-x-1 sm:space-x-6 text-sm font-medium text-slate-600">
          <Link href="/" className="flex items-center space-x-1.5 hover:text-brand-600 transition">
            <Layers className="w-4 h-4" />
            <span>Workspace</span>
          </Link>
          <Link href="/knowledge" className="flex items-center space-x-1.5 hover:text-brand-600 transition">
            <Database className="w-4 h-4" />
            <span>Knowledge Base</span>
          </Link>
          <Link href="/approvals" className="flex items-center space-x-1.5 hover:text-brand-600 transition">
            <ShieldCheck className="w-4 h-4" />
            <span>Approvals</span>
          </Link>
        </nav>

        <div className="flex items-center space-x-3">
          <div className="hidden md:flex flex-col text-right text-xs">
            <span className="font-semibold text-slate-800">Sarah Jenkins</span>
            <span className="text-slate-500">Authorized Approver & Architect</span>
          </div>
          <div className="w-8 h-8 rounded-full bg-slate-200 border border-slate-300 flex items-center justify-center font-bold text-xs text-slate-700">
            SJ
          </div>
        </div>
      </div>
    </header>
  );
}
