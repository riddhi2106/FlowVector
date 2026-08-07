#!/usr/bin/env bash
# Deploy FlowVector frontend to Vercel (Hobby tier — free for personal projects)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend"

if ! command -v npx >/dev/null 2>&1; then
  echo "Error: Node.js/npx required."
  exit 1
fi

echo "==> Deploying frontend to Vercel..."
echo "    Set these env vars in Vercel dashboard (or when prompted):"
echo "      VITE_SUPABASE_URL"
echo "      VITE_SUPABASE_ANON_KEY"
echo "      BACKEND_URL     (Render API URL, e.g. https://flowvector-api.onrender.com)"
echo "      VITE_API_URL    (optional — leave empty to use Vercel /api proxy)"
echo ""

npx vercel@latest --prod
