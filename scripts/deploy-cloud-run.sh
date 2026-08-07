#!/usr/bin/env bash
# Deploy FlowVector to Google Cloud Run (single container: API + frontend)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! command -v gcloud >/dev/null 2>&1; then
  echo "Error: gcloud CLI not found. Install: https://cloud.google.com/sdk/docs/install"
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Error: docker not found."
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "Error: .env not found in project root."
  exit 1
fi

# shellcheck disable=SC1091
set -a && source .env && set +a

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID in .env or export it}"
: "${GCP_REGION:=us-central1}"
: "${SERVICE_NAME:=flowvector}"

IMAGE="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/flowvector/app:latest"

echo "==> Ensuring Artifact Registry repo exists..."
gcloud artifacts repositories describe flowvector \
  --location="$GCP_REGION" \
  --project="$GCP_PROJECT_ID" 2>/dev/null \
  || gcloud artifacts repositories create flowvector \
    --repository-format=docker \
    --location="$GCP_REGION" \
    --project="$GCP_PROJECT_ID"

echo "==> Configuring docker auth..."
gcloud auth configure-docker "${GCP_REGION}-docker.pkg.dev" --quiet

echo "==> Building image..."
docker build \
  --build-arg VITE_SUPABASE_URL="${SUPABASE_URL}" \
  --build-arg VITE_SUPABASE_ANON_KEY="${SUPABASE_ANON_KEY}" \
  -t "$IMAGE" \
  .

echo "==> Pushing image..."
docker push "$IMAGE"

echo "==> Deploying to Cloud Run..."
gcloud run deploy "$SERVICE_NAME" \
  --image "$IMAGE" \
  --region "$GCP_REGION" \
  --project "$GCP_PROJECT_ID" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 1Gi \
  --cpu 1 \
  --timeout 300 \
  --max-instances 3 \
  --set-env-vars "\
ENVIRONMENT=production,\
SUPABASE_URL=${SUPABASE_URL},\
SUPABASE_ANON_KEY=${SUPABASE_ANON_KEY},\
SUPABASE_SERVICE_ROLE_KEY=${SUPABASE_SERVICE_ROLE_KEY},\
SUPABASE_STORAGE_BUCKET=${SUPABASE_STORAGE_BUCKET:-raw-payloads},\
PLAID_CLIENT_ID=${PLAID_CLIENT_ID:-},\
PLAID_SECRET=${PLAID_SECRET:-},\
PLAID_ENV=${PLAID_ENV:-sandbox},\
GOOGLE_API_KEY=${GOOGLE_API_KEY},\
GEMMA_MODEL=${GEMMA_MODEL:-gemma-3-12b-it},\
LLM_PROVIDER=${LLM_PROVIDER:-auto},\
MCP_TENANT_ID=${MCP_TENANT_ID:-},\
CORS_ORIGINS=*"

URL="$(gcloud run services describe "$SERVICE_NAME" --region "$GCP_REGION" --project "$GCP_PROJECT_ID" --format='value(status.url)')"
echo ""
echo "Deployed: $URL"
echo ""
echo "Next steps:"
echo "  1. Open $URL"
echo "  2. Supabase → Authentication → URL Configuration → add $URL to Site URL / Redirect URLs"
echo "  3. Verify: curl $URL/health"
