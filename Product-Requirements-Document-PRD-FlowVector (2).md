# Product Requirements Document (PRD): FlowVector

## 1. Executive Summary
FlowVector is an automated cash-flow analysis and early-warning platform for small businesses. It consolidates banking and accounting data, validates its quality, and uses deterministic models to calculate cash-flow forecasts, burn rate, runway, recurring expenses, and financial anomalies. Unlike general-purpose financial assistants, FlowVector is a strictly governed pipeline: it presents calculated facts and uses a constrained AI explanation layer (Gemma 7B) to convert verified outputs into plain-language summaries. It does not perform arithmetic via LLM, nor does it act as an autonomous agent.

## 2. Problem Statement
Small business owners and fractional CFOs struggle with:
*   **Fragmented Data:** Financial information is scattered across bank portals, CSVs, and accounting software.
*   **Manual Effort:** Identifying recurring subscriptions and trends requires tedious spreadsheet work.
*   **Lack of Visibility:** Existing tools often provide "black-box" forecasts that are difficult to verify or understand.
*   **Interpretation Gap:** Raw financial metrics are often difficult for non-accountants to translate into actionable business context.

## 3. Goals & Objectives
*   **Deterministic Accuracy:** Ensure all financial calculations are performed by verified Python libraries (Pandas/NumPy), not LLMs.
*   **Grounded Explanations:** Provide plain-language insights that are 100% traceable to calculated data.
*   **Zero-Cost Prototype:** Utilize a "Local-First" architecture with free-tier cloud services (Supabase, Vercel, Render) and local LLM execution (Gemma via Ollama).
*   **Reproducibility:** Every analysis run must reference an immutable data snapshot and versioned models.

## 4. Target Users / Stakeholders
*   **Small Business Owner:** Needs a quick, plain-language overview of cash health and upcoming shortfalls.
*   **Accountant / Fractional CFO:** Requires calculation transparency, audit trails, and exportable, reproducible results.
*   **Administrator:** Manages system connections, user permissions, and data retention policies.

## 5. Functional Requirements

### 5.1 Data Ingestion & Normalization (FR-1)
*   **FR-1.1:** Support CSV bank statement uploads with mandatory column mapping (Date, Description, Amount).
*   **FR-1.2:** Integrate Plaid Sandbox for mock banking data synchronization.
*   **FR-1.3:** Normalize all inputs into a Canonical Ledger schema (PostgreSQL) with standardized categories.
*   **FR-1.4:** Perform reconciliation checks to identify duplicate transactions and missing periods.

### 5.2 Deterministic Analysis (FR-2)
*   **FR-2.1 (Financial Metrics):** Calculate current cash position, burn rate, and estimated runway.
*   **FR-2.2 (Forecasting):** Generate a 30/60/90-day baseline cash-flow forecast using statistical models (scikit-learn).
*   **FR-2.3 (Anomaly Detection):** Identify unusual transaction amounts or frequencies using Isolation Forest algorithms.
*   **FR-2.4 (Recurring Expenses):** Detect subscriptions and regular outflows based on merchant patterns and intervals.

### 5.3 AnalysisRun Lifecycle (FR-3)
*   **FR-3.1:** Implement a state machine for analysis runs: `CREATED` → `VALIDATING_DATA` → `RUNNING_ANALYSIS` → `VALIDATING_RESULTS` → `GENERATING_INSIGHTS` → `COMPLETED`.
*   **FR-3.2:** Store every completed run as an immutable record in Supabase, including the `snapshot_id` and model versions.

### 5.4 Explanation & Reporting (FR-4)
*   **FR-4.1:** Generate plain-language summaries using Gemma 7B based *only* on the `AnalysisRun` output.
*   **FR-4.2 (Factual Validator):** A secondary Python service must verify that every number in the AI narrative exists in the structured analysis result.
*   **FR-4.3:** Display a visual dashboard with Recharts showing the forecast trend and confidence bands.

## 6. Non-Functional Requirements
*   **NFR-1.1 (Performance):** Analysis pipeline (Ingestion to Aggregation) must complete in < 15 seconds for datasets up to 5,000 transactions.
*   **NFR-1.2 (Security):** All data at rest must be encrypted (AES-256 via Supabase). All transit must use TLS 1.3.
*   **NFR-1.3 (Availability):** The dashboard must remain functional (showing metrics/charts) even if the local LLM (Gemma) is offline.
*   **NFR-1.4 (Scalability):** Support multi-tenant isolation using Supabase Row-Level Security (RLS).

## 7. System Architecture Overview
The system follows a linear, deterministic pipeline:
1.  **Ingestion:** Provider Gateway lands raw data in Supabase Storage.
2.  **Normalization:** Data is cleaned and moved to the Canonical Ledger.
3.  **Coordination:** FastAPI Background Tasks trigger the Analysis Engines.
4.  **Aggregation:** Results are sealed into an `AnalysisRun`.
5.  **Insight:** Gemma 7B generates a narrative summary.
6.  **Validation:** Factual Validator checks the narrative for accuracy.
7.  **Delivery:** React Dashboard displays the verified results.

## 8. Tech Stack
*   **Frontend:** React v18, Tailwind CSS, Recharts (Hosted on Vercel Hobby).
*   **Backend:** FastAPI, Python 3.11 (Hosted on Render Free/Local).
*   **Database & Auth:** Supabase (PostgreSQL) with RLS.
*   **LLM:** Gemma 7B-it running locally via Ollama.
*   **LLM Security:** Enkrypt Explore (Redaction & Injection protection).
*   **Data Science:** Pandas, NumPy, scikit-learn.
*   **Orchestration:** Local SQLite state machine + FastAPI Background Tasks.

## 9. Data Requirements
*   **Raw Storage:** Immutable JSON/CSV payloads stored in Supabase S3-compatible buckets.
*   **Canonical Ledger:** PostgreSQL tables for `transactions`, `accounts`, and `balances`.
*   **Analysis Store:** `analysis_runs` table containing JSONB blobs of engine outputs and `snapshot_metadata`.

## 10. API Specifications
*   **POST `/api/v1/ingest`:** Accepts CSV or triggers Plaid sync.
*   **POST `/api/v1/analysis/run`:** Initiates the deterministic workflow.
*   **GET `/api/v1/analysis/{run_id}`:** Returns the immutable results and AI narrative.
*   **GET `/api/v1/dashboard/summary`:** Fetches the latest completed `AnalysisRun`.

## 11. Security Requirements
*   **Tenant Isolation:** Enforced via Supabase JWT and PostgreSQL RLS policies.
*   **PII Minimization:** Model Gateway (Enkrypt) redacts account numbers and sensitive names before sending data to Gemma.
*   **Secrets Management:** OAuth tokens and API keys stored in Supabase Vault / Local `.env`.

## 12. Prompt Engineering (CRISPE Framework)
The **Financial Insight Generator** (Gemma) uses the following prompt structure:

*   **Capacity & Role:** "You are a senior financial analyst. Your role is to summarize structured analysis results for a business owner."
*   **Insight:** "You are provided with a JSON object containing: 1) Cash metrics, 2) Forecasts, 3) Anomalies. Do not use external data."
*   **Statement:** "Summarize the cash-flow health. Highlight the runway and any critical anomalies. Use bullet points."
*   **Personality:** "Professional, concise, and objective. Avoid providing prescriptive financial advice."
*   **Experiment:** "If the data quality score is below 70%, start the summary with a data-quality warning."

## 13. Success Metrics
*   **KPI-1:** 100% of numerical statements in AI narratives must match the `AnalysisRun` data.
*   **KPI-2:** Zero cross-tenant data leaks in automated RLS testing.
*   **KPI-3:** Successful detection of 95% of "Duplicate Transaction" test cases.
*   **KPI-4:** System operational cost remains $0.00 for the prototype phase.

## 14. Timeline & Milestones
*   **Phase 1 (Foundation):** Supabase setup, CSV ingestion, and Canonical Ledger schema.
*   **Phase 2 (Analysis):** Implementation of Python Metrics and Forecasting engines.
*   **Phase 3 (AI Layer):** Local Ollama/Gemma integration and Factual Validator.
*   **Phase 4 (Frontend):** React Dashboard and Alerting UI.

## 15. Open Questions & Risks
*   **Risk:** Local machine compute limits may slow down Gemma's inference time for large summaries.
*   **Risk:** CSV formats vary significantly between banks; initial version will support a "Standard Template" only.
*   **Question:** Should the system support manual categorization overrides, and how does that affect the `AnalysisRun` immutability? (Current decision: Overrides trigger a *new* run).