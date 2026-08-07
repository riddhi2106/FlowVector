#!/usr/bin/env bash
# Build and run FlowVector locally in production mode (Docker)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "Error: .env not found"
  exit 1
fi

set -a && source .env && set +a

docker build \
  --build-arg VITE_SUPABASE_URL="${SUPABASE_URL}" \
  --build-arg VITE_SUPABASE_ANON_KEY="${SUPABASE_ANON_KEY}" \
  -t flowvector:local \
  .

docker run --rm -p 8080:8080 \
  --env-file .env \
  -e ENVIRONMENT=production \
  -e PORT=8080 \
  flowvector:local
