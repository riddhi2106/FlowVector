#!/usr/bin/env bash
# Print Render env vars from local .env (paste into Render dashboard after Blueprint deploy)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="${ROOT}/.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Error: .env not found at $ENV_FILE"
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

VERCEL_URL="${1:-}"

echo "=== Render environment variables ==="
echo "Render service settings:"
echo "  Root Directory: (leave empty — repo root, NOT backend/ or frontend/)"
echo "  Dockerfile path: backend/Dockerfile"
echo "  Docker context: backend"
echo ""
echo "Copy these into Render → flowvector-api → Environment"
echo ""
echo "SUPABASE_URL=${SUPABASE_URL}"
echo "SUPABASE_ANON_KEY=${SUPABASE_ANON_KEY}"
echo "SUPABASE_SERVICE_ROLE_KEY=${SUPABASE_SERVICE_ROLE_KEY}"
echo "SUPABASE_STORAGE_BUCKET=${SUPABASE_STORAGE_BUCKET:-raw-payloads}"
echo "GOOGLE_API_KEY=${GOOGLE_API_KEY}"
echo "GEMMA_MODEL=${GEMMA_MODEL:-gemma-3-12b-it}"
echo "LLM_PROVIDER=${LLM_PROVIDER:-auto}"
echo "PLAID_CLIENT_ID=${PLAID_CLIENT_ID:-}"
echo "PLAID_SECRET=${PLAID_SECRET:-}"
echo "PLAID_ENV=${PLAID_ENV:-sandbox}"
echo "MCP_TENANT_ID=${MCP_TENANT_ID:-}"
if [[ -n "$VERCEL_URL" ]]; then
  echo "CORS_ORIGINS=${VERCEL_URL}"
else
  echo "CORS_ORIGINS=https://YOUR-APP.vercel.app"
fi
echo ""
echo "=== After Render deploys ==="
echo "1. Copy API URL (e.g. https://flowvector-api.onrender.com)"
echo "2. Vercel → Settings → Environment Variables:"
echo "   VITE_API_URL=<render-api-url>"
echo "3. Supabase → Auth → add Vercel URL to Site URL + Redirect URLs"
echo "4. Vercel → BACKEND_URL=<render-api-url> (enables /api proxy; no rebuild needed)"
echo "5. Redeploy Vercel: cd frontend && vercel --prod"
