const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export async function fetchJson(endpoint: string, options: RequestInit = {}) {
  const token = typeof window !== 'undefined' ? localStorage.getItem("token") : null;
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || `Request failed with status ${res.status}`);
  }

  return res.json();
}

export const api = {
  // Documents
  getDocuments: () => fetchJson("/documents"),
  getDocument: (id: string) => fetchJson(`/documents/${id}`),
  createDocument: (formData: FormData) => fetchJson("/documents", { method: "POST", body: formData }),
  getExportUrl: (id: string) => `${API_BASE}/documents/${id}/export`,

  // Workflows
  startWorkflow: (documentId: string, payload: any) =>
    fetchJson(`/workflows/${documentId}/start`, { method: "POST", body: JSON.stringify(payload) }),
  resumeWorkflow: (threadId: string, answers: any) =>
    fetchJson(`/workflows/${threadId}/resume`, { method: "POST", body: JSON.stringify({ answers }) }),
  getWorkflowState: (threadId: string) => fetchJson(`/workflows/${threadId}`),

  // Approvals
  getApprovals: () => fetchJson("/approvals"),
  submitForApproval: (documentId: string) =>
    fetchJson(`/approvals/${documentId}/submit-for-approval`, { method: "POST" }),
  recordApprovalDecision: (approvalId: string, payload: { approved: boolean; version_hash: string; comments?: string; thread_id?: string }) =>
    fetchJson(`/approvals/${approvalId}/decision`, { method: "POST", body: JSON.stringify(payload) }),

  // Knowledge
  getKnowledgeSources: () => fetchJson("/knowledge/sources"),
  uploadKnowledgeSource: (formData: FormData) =>
    fetchJson("/knowledge/sources", { method: "POST", body: formData }),

  // Templates
  getTemplates: () => fetchJson("/templates"),
  uploadTemplate: (formData: FormData) =>
    fetchJson("/templates", { method: "POST", body: formData }),
};
