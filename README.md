# FlowVector

Automated cash-flow analysis and early-warning platform for small businesses. All financial calculations are deterministic (Pandas/NumPy/scikit-learn); AI explanations are generated separately via Gemma 7B and validated for factual accuracy.

## Architecture

```
CSV/Plaid → Ingestion → Canonical Ledger (Supabase) → Analysis Engines → AnalysisRun → Gemma Narrative → Factual Validator → Dashboard
```

## Project Structure

```
VectorFlow/
├── backend/          # FastAPI + Python analysis engines
├── supabase/         # PostgreSQL migrations (Canonical Ledger schema)
├── sample-data/      # Test CSV files
└── frontend/         # React dashboard (Phase 4)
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

Without Supabase credentials, the backend runs in **local in-memory mode** — fine for development and testing.

### 2. Test the Pipeline

```bash
# Ingest sample CSV
curl -X POST http://localhost:8000/api/v1/ingest \
  -F "file=@../sample-data/sample_transactions.csv" \
  -F "account_name=Business Checking"

# Run analysis (use snapshot_id from ingest response)
curl -X POST http://localhost:8000/api/v1/analysis/run \
  -H "Content-Type: application/json" \
  -d '{"snapshot_id": "<SNAPSHOT_ID>"}'

# Get results
curl http://localhost:8000/api/v1/dashboard/summary
```

### 3. Supabase Setup

1. Create a project at [supabase.com](https://supabase.com)
2. Run the migration in `supabase/migrations/001_initial_schema.sql`
3. Create a storage bucket named `raw-payloads`
4. Copy `.env.example` to `.env` and fill in credentials

### 4. Ollama (Optional — Phase 3)

```bash
ollama pull gemma:7b
```

If Ollama is offline, the dashboard still shows metrics and charts (NFR-1.3).

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/ingest` | Upload CSV bank statement |
| POST | `/api/v1/analysis/run` | Start deterministic analysis pipeline |
| GET | `/api/v1/analysis/{run_id}` | Get analysis run details |
| GET | `/api/v1/dashboard/summary` | Latest completed analysis |

## Development Phases

- **Phase 1 (current):** Supabase schema, CSV ingestion, Canonical Ledger
- **Phase 2:** Metrics, forecasting, anomaly detection, recurring expense engines
- **Phase 3:** Ollama/Gemma integration, Factual Validator, Enkrypt redaction
- **Phase 4:** React dashboard with Recharts

## Tech Stack

- **Backend:** FastAPI, Python 3.11+, Pandas, scikit-learn
- **Database:** Supabase (PostgreSQL + RLS)
- **LLM:** Gemma 7B via Ollama (local)
- **Frontend:** React 18, Tailwind, Recharts (Phase 4)
