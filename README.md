# Document Operations Agent (Free-Resource-First Stack)

A controlled document-production platform with an agentic workflow, built as a modular monolith that runs entirely on **free, open-source tools and local resources by default** — with optional support for genuinely free hosted tiers (Gemini API free tier & Supabase Free).

Powered by FastAPI, PostgreSQL + pgvector, Sentence Transformers, Ollama, LangGraph, python-docx, LibreOffice, and Next.js.

## Free-Resource-First Stack

| Component | Default (Zero-Cost Local) | Optional Free Hosted / Alternative |
| :--- | :--- | :--- |
| **Orchestration** | LangGraph (Open Source) | — |
| **LLM Inference** | **Ollama** (`llama3.2` or any local model) | Gemini API Free Tier (`gemini-2.5-flash`) / Offline `mock` |
| **Embeddings & RAG** | **Sentence Transformers** (`all-MiniLM-L6-v2`, 384-dim) + local **pgvector** | **Supabase Free** PostgreSQL + pgvector |
| **PDF / DOCX Parsing** | **PyMuPDF** + **pdfplumber** + **python-docx** | **OCRmyPDF** + **Tesseract OCR** (auto-triggered for scanned PDFs only) |
| **Document Export** | **python-docx** (DOCX) + **LibreOffice** headless (PDF) | — |
| **File Storage** | Local Filesystem (`./storage`) | **Supabase Storage Free** (50 MB max file size guard) |
| **Authentication** | Local JWT (`python-jose` + `bcrypt`) | **Supabase Auth Free** |
| **Background Queue** | Synchronous or local **Redis + Celery** via Docker | — |
| **Observability** | Python Structured Logging | Self-hosted **Langfuse** (`http://localhost:3001`) |

## Key Features
- **Deterministic Agent Orchestration**: LangGraph workflow enforcing planning, retrieval, drafting, validation, review, and export.
- **Structural Citations**: Direct database-backed claims mapped to immutable chunk IDs with anti-hallucination validation.
- **Human-in-the-Loop Checkpoints**: Non-blocking resumable checkpoints for missing information and authorized human approval.
- **Content Hash-Bound Approvals**: Cryptographically binds approvals to SHA-256 version hashes to prevent unauthorized modifications.
- **Branded Template Exporting**: Generates production-ready DOCX proposals and optional LibreOffice PDF exports strictly honoring corporate styles.
- **Append-Only Audit Trail**: Records every operational event without logging secrets or raw sensitive document bodies.

---

## Local Tool Installation & Setup

### 1. Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- **Docker & Docker Compose** (for PostgreSQL + pgvector and Redis)

### 2. Ollama Installation & Model Setup (Default Local LLM)
1. Install Ollama from [https://ollama.com/download](https://ollama.com/download) (or run via Docker using `docker compose --profile local-llm up -d`).
2. Pull the default open-weight model:
   ```bash
   ollama pull llama3.2
   ```
3. Ensure Ollama is serving on `http://localhost:11434` (`ollama serve`).
4. *(Optional)* To use the **Gemini API free tier** instead, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=<your-free-key>` in `backend/.env`. Set `LLM_QUOTA_FALLBACK_PROVIDER=ollama` if you want automatic fallback to local Ollama when Gemini free quota is exhausted.

### 3. PostgreSQL + pgvector Setup & Migrations
Start PostgreSQL (with `pgvector` pre-installed) and Redis locally via Docker Compose:
```bash
cd infrastructure
docker compose up -d postgres redis
```
Apply Alembic database migrations (sets up the 384-dim `VECTOR(384)` schema for `all-MiniLM-L6-v2`):
```bash
cd ../backend
alembic upgrade head
```

### 4. Scanned PDF OCR Setup (Tesseract & OCRmyPDF — Optional)
Digital PDFs are parsed directly via PyMuPDF and `pdfplumber` without OCR. Local OCR is invoked **only** when a PDF appears scanned:
- **Windows**:
  - Install Tesseract OCR: `winget install UB-Mannheim.TesseractOCR` (ensure `C:\Program Files\Tesseract-OCR` is on `PATH`).
  - Optional OCRmyPDF: `pip install ocrmypdf` (with Ghostscript & Tesseract on `PATH`).
- **Ubuntu/Debian**:
  ```bash
  sudo apt-get install -y tesseract-ocr ocrmypdf
  ```
- **macOS**:
  ```bash
  brew install tesseract ocrmypdf
  ```
*(The provided [backend/Dockerfile](backend/Dockerfile) pre-installs `tesseract-ocr` and `ocrmypdf` automatically.)*

### 5. LibreOffice Setup (DOCX-to-PDF Export — Optional)
Required only when downloading `?format=pdf` exports:
- **Windows**: `winget install TheDocumentFoundation.LibreOffice`
- **Ubuntu/Debian**: `sudo apt-get install -y libreoffice-writer`
- **macOS**: `brew install --cask libreoffice`

### 6. Supabase Free Hosted Setup (Optional Alternative to Local Postgres/Storage/Auth)
1. Create a free project at [https://supabase.com](https://supabase.com).
2. In Supabase SQL Editor, run `CREATE EXTENSION IF NOT EXISTS vector;` and execute `alembic upgrade head` (or run [infrastructure/init.sql](infrastructure/init.sql)) against your Supabase PostgreSQL URI.
3. Configure `backend/.env` from `backend/.env.example`:
   - `DATABASE_URL=postgresql+psycopg://postgres:<PASSWORD>@db.<PROJECT>.supabase.co:5432/postgres?sslmode=require`
   - `STORAGE_BACKEND=supabase` (create a private bucket named `document-operations` in Supabase Storage)
   - `SUPABASE_URL=https://<PROJECT>.supabase.co`
   - `SUPABASE_ANON_KEY=<anon-key>`
   - `SUPABASE_SERVICE_ROLE_KEY=<service-role-key>` (backend only, never expose to frontend)
   - `AUTH_PROVIDER=supabase` and `SUPABASE_JWT_SECRET=<jwt-secret>`

---

## Running the Project

### Backend Setup & Run
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Start FastAPI
uvicorn app.main:app --reload --port 8000
```

### Run Tests (Offline, Zero Paid Keys Required)
```bash
python -m pytest backend/tests -v
```

### Run End-to-End Demo Script
```bash
# Windows PowerShell
$env:PYTHONPATH="backend"; python demo_data\run_demo.py
```

### Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
