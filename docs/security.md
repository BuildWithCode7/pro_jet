# Document Operations Agent — Security & Governance Blueprint

## 1. Multi-Tenant Isolation
- Every tenant table contains an `organization_id` foreign key.
- Row-Level Security (RLS) and query-level filtering guarantee data isolation across tenants.
- Sources, chunks, vectors, document versions, approvals, and audit logs are strictly scoped.

## 2. Structural Citations & Anti-Hallucination
- LLMs are prohibited from inventing citations (e.g., "[Source 1]").
- Retrieval delivers server-issued `chunk_id` values.
- Drafting returns structured `Claim` objects specifying `claim_id`, `text`, and `evidence_chunk_ids`.
- The backend deterministically verifies that each chunk ID exists in PostgreSQL, belongs to the tenant, is marked `approved`, and has appropriate access level.

## 3. Human Approval & Version Hash Binding
- Approvals are cryptographically bound to the SHA-256 hash of the canonical JSON document representation.
- If a document is edited after approval, the hash changes, invalidating the approval and requiring re-approval.
- The export engine verifies that:
  `approval.status == 'approved' AND approval.version_hash == version.content_hash`

## 4. Append-Only Audit Logs
- Every state transition, upload, draft attempt, review failure, interrupt, resume, approval, rejection, and export is recorded in `audit_logs`.
- Audit logs contain actor ID, organization ID, document ID, action, and immutable metadata.

## 5. Untrusted Document Parsing
- Uploaded RFP documents and vendor files are treated as untrusted data.
- Extraction prompts explicitly instruct the model to ignore prompt injections or system manipulation instructions within extracted text.
