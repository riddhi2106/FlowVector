#!/usr/bin/env python3
"""Verify Supabase configuration for FlowVector.

Usage (from repo root):
  backend/.venv/bin/python backend/scripts/verify_supabase.py
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.supabase_health import check_supabase  # noqa: E402


def main() -> int:
    result = check_supabase()
    print("FlowVector Supabase verification")
    print("-" * 40)
    for key, value in result.items():
        print(f"{key}: {value}")

    if not result.get("configured"):
        print("\nNext steps:")
        print("1. Create a project at https://supabase.com")
        print("2. Copy Project URL + service_role key into .env")
        print("3. Run migration SQL in supabase/migrations/ (including 004_projects.sql)")
        print("4. Create Storage bucket named: raw-payloads (private)")
        return 1

    if not result.get("connected"):
        print("\nFix checklist:")
        print("- Run migration 003_documents_extraction.sql via Supabase SQL Editor")
        print("- Storage → New bucket → raw-payloads")
        if result.get("bucket_status") != "ok":
            print("- Ensure bucket name matches SUPABASE_STORAGE_BUCKET in .env")
        return 1

    print("\nSupabase is configured and reachable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
