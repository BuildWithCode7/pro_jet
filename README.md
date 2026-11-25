# Document Operations Agent

A controlled document-production platform with an agentic workflow, built as a modular monolith.
Powered by FastAPI, PostgreSQL + pgvector, LangGraph, python-docx, and Next.js.

## Key Features
- **Deterministic Agent Orchestration**: LangGraph workflow enforcing planning, retrieval, drafting, validation, review, and export.
- **Structural Citations**: Direct database-backed claims mapped to immutable chunk IDs with anti-hallucination validation.
- **Human-in-the-Loop Checkpoints**: Non-blocking resumable checkpoints for missing information and authorized human approval.
- **Content Hash-Bound Approvals**: Cryptographically binds approvals to version hashes to prevent unauthorized modifications.
- **Branded Template Exporting**: Generates production-ready DOCX proposals strictly honoring corporate styles and sections.
- **Audit Trail**: Append-only log recording every operational action.

## Quickstart

### Prerequisites
- Python 3.11+
- Node.js 18+
- Docker & Docker Compose (or local PostgreSQL with pgvector)

### Backend Setup
```bash
cd backend
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Unix:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Start the API
uvicorn app.main:app --reload --port 8000
```

### Infrastructure Setup
```bash
cd infrastructure
docker compose up -d
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
