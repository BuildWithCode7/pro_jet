import "./globals.css";
import Navbar from "@/components/Navbar";

export const metadata = {
  title: "Document Operations Agent — Governed RFP Production",
  description: "Controlled document-production platform with verifiable agentic workflows and structural citations.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
        <Navbar />
        <main className="flex-1">{children}</main>
        <footer className="border-t border-slate-200 py-6 text-center text-xs text-slate-500 bg-white">
          Document Operations Agent &copy; 2026. Controlled Document Production Platform with Deterministic Governance.
        </footer>
      </body>
    </html>
  );
}
