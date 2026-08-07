# FlowVector

Document intelligence platform — extract structured data from PDFs and images (invoices, resumes, contracts, receipts, and more). Text extraction is deterministic; field extraction uses schema-guided LLM output validated against source text.

## Architecture

```
PDF/Image → Text Extraction → Document Classifier → Schema Extractor → Validator → Structured JSON + Audit Export
```

Supported document types: **invoice**, **resume**, **contract**, **receipt**, **bank_statement** (auto-detect or manual hint).

## Project Structure

```
FlowVector/
├── backend/          # FastAPI + extraction pipeline
├── supabase/         # PostgreSQL migrations
├── sample-data/      # Sample files for testing
└── frontend/         # React dashboard
```

## Quick Start (Local Dev)

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

For **image OCR**, install [Tesseract](https://github.com/tesseract-ocr/tesseract) on your system. PDFs with a text layer work without OCR.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

### 3. Test extraction

```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "file=@your-invoice.pdf" \
  -F "document_type=invoice"
```

### 4. Supabase Setup

1. Create a project at [supabase.com](https://supabase.com)
2. Run migrations in `supabase/migrations/` (001, 002, **003_documents_extraction.sql**)
3. Create storage bucket: `raw-payloads` (private)
4. Copy `.env.example` to `.env` and fill in credentials

### 5. Ollama (field extraction)

```bash
ollama pull gemma:7b
```

Structured field extraction uses Ollama when available. Text extraction and classification work without it.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload PDF/image and run extraction |
| GET | `/api/v1/extractions` | List extraction runs |
| GET | `/api/v1/extractions/{run_id}` | Get structured extraction result |
| GET | `/api/v1/extractions/{run_id}/export` | Download JSON/CSV audit export |
| GET | `/api/v1/dashboard/summary` | Dashboard stats |

## Pipeline stages

1. **EXTRACTING_TEXT** — pdfplumber (PDF) or Tesseract (images)
2. **CLASSIFYING** — keyword-based document type detection
3. **EXTRACTING** — schema-guided extraction (regex + Ollama JSON)
4. **VALIDATING** — grounding check (extracted values must appear in source text)

## Tech Stack

- **Backend:** FastAPI, pdfplumber, Pillow, pytesseract, Ollama/Gemma
- **Frontend:** React, Vite, Tailwind
- **Database:** Supabase PostgreSQL + Storage + Auth (RLS)

## Legacy

The previous cash-flow / CSV / Plaid analysis code remains in `backend/app/services/` and `backend/app/api/v1/routes.py` but is no longer mounted. The product has pivoted to document extraction.
