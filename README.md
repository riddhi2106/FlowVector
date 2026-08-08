# FlowVector

**Cash-flow clarity** from the documents you already have.

FlowVector extracts structured data from bank statements, invoices, and receipts, builds a project-scoped cash ledger (with invoice↔bank dedup), then computes burn, runway, and forecasts with **deterministic engines**. AI explains verified numbers and a **Cash Operating Guide** ranks concrete next moves — it does not invent arithmetic.

Live demo: [flow-vector.vercel.app](https://flow-vector.vercel.app) (API on Render).

## What it does

- **Landing + auth** — public `/`, signed-in app under `/app`
- **Async extract** — upload returns immediately; background jobs run OCR → classify → LLM extract → validate, with live progress
- **Multi-document upload** — invoices, receipts, bank statements, contracts, resumes
- **Cash Flow** — position, burn, runway, monthly forecast, data-quality score, AI summary
- **Cash Operating Guide** — ranked actions (protect runway, cut recurring spend, chase receivables) each citing metric refs
- **History** — view / export / remove uploads or clear a project
- **Plaid sandbox** — optional live bank link alongside PDF extraction
- **Multi-tenant** — Supabase Auth + RLS, project-scoped data

## Architecture

```
PDF/Image
  → queue upload
  → text/OCR → classify → schema extract (LLM) → ground against source
  → cash ledger + dedup
  → deterministic metrics / forecast / action playbook
  → AI narrative (explanation only)
```

Supported document types: **invoice**, **receipt**, **bank_statement**, **contract**, **resume** (auto-detect or hint).

## Project structure

```
FlowVector/
├── backend/           # FastAPI API + extraction + cash engines
├── frontend/          # React (Vite) — landing + /app dashboard
├── supabase/          # SQL migrations (Auth, docs, projects, Plaid)
├── sample-data/       # Sample CSVs / fixtures
├── render.yaml        # Render API blueprint
└── .env.example       # Root env template
```

## Quick start (local)

### 1. Environment

```bash
cp .env.example .env
# Fill SUPABASE_*, GOOGLE_API_KEY, optional PLAID_*
```

Recommended LLM (fast extraction):

```bash
GEMMA_MODEL=gemini-2.5-flash-lite
LLM_PROVIDER=auto
```

### 2. Supabase

1. Create a project at [supabase.com](https://supabase.com)
2. Run migrations in `supabase/migrations/` in order (`001` … `005`)
3. Create private storage bucket: `raw-payloads`
4. Copy URL + anon + service role keys into `.env`

### 3. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Unset any stale GEMMA_MODEL in your shell so .env wins:
unset GEMMA_MODEL
uvicorn app.main:app --reload --port 8000
```

For scanned images/PDFs, install [Tesseract](https://github.com/tesseract-ocr/tesseract). Digital PDFs with a text layer work without it.

### 4. Frontend

```bash
cd frontend
cp .env.example .env   # VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY
npm install
npm run dev
# → http://localhost:5173  (proxies /api → :8000)
```

### 5. Optional: Ollama fallback

Used only when `GOOGLE_API_KEY` is unset (or `LLM_PROVIDER=ollama`):

```bash
ollama pull gemma:7b
```

## App routes

| Path | Description |
|------|-------------|
| `/` | Landing (signed-out) |
| `/login` | Sign in / sign up |
| `/app` | Dashboard |
| `/app/extract` | Multi-upload + live extraction progress |
| `/app/cashflow` | Metrics, operating guide, forecast, AI summary |
| `/app/history` | Extraction history (remove / clear) |

## Main API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Accept file; queue extraction (returns run id) |
| GET | `/api/v1/extractions/{run_id}` | Poll status / result |
| GET | `/api/v1/extractions?project_id=` | List runs |
| DELETE | `/api/v1/extractions/{run_id}` | Remove a run (+ orphaned document) |
| DELETE | `/api/v1/extractions?project_id=` | Clear project uploads |
| GET | `/api/v1/cashflow/analysis?project_id=` | Metrics, actions, narrative |
| GET | `/api/v1/dashboard/summary?project_id=` | Dashboard stats |
| GET/POST | `/api/v1/plaid/*` | Link token, exchange, sync, sandbox demo |

Upload response is immediate (`status: CREATED`). Poll `GET /extractions/{run_id}` through `EXTRACTING_TEXT` → `CLASSIFYING` → `EXTRACTING` → `VALIDATING` → `COMPLETED` / `FAILED`.

## Pipeline stages

1. **CREATED** — queued after upload  
2. **EXTRACTING_TEXT** — pdfplumber / Tesseract  
3. **CLASSIFYING** — keyword document type detection  
4. **EXTRACTING** — schema-guided LLM JSON (+ regex assists)  
5. **VALIDATING** — grounding check vs source text  
6. **COMPLETED** / **FAILED**

## Deploy

- **Frontend:** Vercel — root directory `frontend` (see `frontend/vercel.json`; `/api/*` rewrites to Render)
- **API:** Render — `render.yaml` (Docker `backend/Dockerfile`). Set `SUPABASE_*`, `GOOGLE_API_KEY`, `GEMMA_MODEL=gemini-2.5-flash-lite`, Plaid keys as needed.

If Vercel Git auto-deploy is disconnected, redeploy with:

```bash
cd frontend && npx vercel deploy --prod
```

## Tech stack

| Layer | Stack |
|-------|--------|
| Frontend | React, Vite, Tailwind, Recharts, Supabase Auth |
| Backend | FastAPI, pdfplumber, Pillow, pytesseract |
| Data | Supabase Postgres + Storage + RLS |
| LLM | Google AI Studio (`gemini-2.5-flash-lite` default), Ollama fallback |
| Banking | Plaid (sandbox) |
| Hosting | Vercel + Render |

## Design principles (for demos / judges)

1. **Deterministic cash math** — burn, runway, forecast, action playbook  
2. **AI for explanation** — narratives and extraction; not inventing totals  
3. **Document-native** — works from PDFs even without a live bank connection  
4. **Multi-tenant ready** — Auth + RLS + projects  

## License

Private / project use unless otherwise stated.
