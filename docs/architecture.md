# Document Operations Agent — Architecture

## 1. System Overview
The Document Operations Agent is a controlled document-production platform with an agentic workflow, built as a modular monolith.
Unlike standard conversational agents that emit uncontrolled text, this system enforces verifiable provenance, structural citations, policy compliance, immutable versioning, role-based approval gates, and branded template exports.

## 2. Core Pillars
1. **Provenance & Citation Verification**: Every claim made in a generated proposal links to a database-verified source chunk UUID. No hallucinations or phantom sources are permitted.
2. **Deterministic Governance**: Business rules, tenant boundaries, role checks, and approval locks are enforced in deterministic application code, not delegated to model discretion.
3. **Immutable Versioning**: Drafts, revisions, and approvals are cryptographically hashed and versioned. Once approved, a document version cannot be modified in place.
4. **Human-in-the-Loop Checkpoints**: Using LangGraph `interrupt()` primitives, the workflow halts when vital requirements or information are absent, and halts again after review to require an authorized human sign-off on the exact content hash before export.
5. **Template-Driven Export**: Output DOCX files preserve official corporate styling, headers, footers, and structure.

## 3. Architecture Diagram
```
+-------------------------------------------------------------+
|                      Next.js Frontend                       |
|   (Workspace, Creation, Tiptap Editor, Review, Approvals)   |
+------------------------------+------------------------------+
                               | REST / SSE
+------------------------------v------------------------------+
|                    FastAPI Backend Core                     |
|  - Auth & RBAC (Requester, Reviewer, Approver, Admin)       |
|  - Ingestion (PDF / DOCX structure-aware parsing)           |
|  - Storage Engine (S3 / Local Encrypted Vault)              |
|  - Citation & Integrity Evaluator                           |
|  - Versioning & Immutable Hash Service                      |
|  - Append-Only Audit Logging                                |
+------------------------------+------------------------------+
                               |
+------------------------------v------------------------------+
|                     LangGraph Workflow                      |
|                                                             |
|  [Intake] -> [Extract RFP] -> [Planner]                     |
|                                  |                          |
|                     (Missing info?)                         |
|                     /             \                         |
|                  [Yes]            [No]                      |
|                    v                v                       |
|              [Interrupt:        [Retrieve]                  |
|              User Input]            |                       |
|                    \                v                       |
|                     +---------> [Drafting]                  |
|                                     |                       |
|                                 [Review]                    |
|                                     |                       |
|                               (Pass check?)                 |
|                               /           \                 |
|                            [No]           [Yes]             |
|                              v              v               |
|                           [Revise]   [Create Version]       |
|                                             |               |
|                                      [Interrupt:            |
|                                     Human Approval]         |
|                                             |               |
|                                        (Approved?)          |
|                                        /        \           |
|                                     [No]        [Yes]       |
|                                      v            v         |
|                                  [Reject]    [Export DOCX]  |
+-------------------------------------------------------------+
```
