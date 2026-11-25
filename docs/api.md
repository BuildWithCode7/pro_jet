# Document Operations Agent API Reference

Base URL: `/api/v1`

## Authentication & Session
- `POST /api/v1/auth/register`: Register new organization and initial administrator.
- `POST /api/v1/auth/login`: Authenticate and receive JWT Bearer token.
- `GET /api/v1/auth/me`: Current user profile, organization, and role.

## Documents
- `POST /api/v1/documents`: Upload RFP or create document record (multipart file or JSON).
- `GET /api/v1/documents`: List documents for tenant with status and version indicators.
- `GET /api/v1/documents/{id}`: Detailed document status, outline, requirements, current draft.
- `POST /api/v1/documents/{id}/generate`: Trigger autonomous workflow generation.
- `GET /api/v1/documents/{id}/versions`: Complete immutable version history.
- `GET /api/v1/documents/{id}/export?format=docx`: Download signed branded DOCX export (`format=pdf` converts via LibreOffice headless).

## Workflows & Human Checkpoints
- `GET /api/v1/workflows/{thread_id}`: Inspect live LangGraph execution state and active interrupts.
- `POST /api/v1/workflows/{thread_id}/resume`: Resume interrupted workflow (providing missing requirements or clarifications).

## Approvals
- `GET /api/v1/approvals`: List pending approvals requiring authorized review.
- `POST /api/v1/approvals/{id}`: Approve or reject specific document version bound to content hash.

## Knowledge & Ingestion
- `POST /api/v1/knowledge/sources`: Upload and ingest knowledge document (PDF/DOCX) into pgvector chunks.
- `GET /api/v1/knowledge/sources`: List knowledge documents with approval and chunk statuses.
- `POST /api/v1/knowledge/sources/{id}/approve`: Mark knowledge source as approved for citation.

## Templates
- `POST /api/v1/templates`: Upload brand-compliant DOCX template with placeholder structure.
- `GET /api/v1/templates`: List approved tenant templates.
