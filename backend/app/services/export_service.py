import csv
import io
import json
from datetime import datetime
from uuid import UUID

from app.services.analysis_pipeline import get_run_detail
from app.services.data_store import get_snapshot


def build_audit_payload(run_id: UUID) -> dict:
    detail = get_run_detail(run_id)
    if not detail:
        raise ValueError("Analysis run not found")

    snapshot = get_snapshot(detail.snapshot_id)
    return {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "run": detail.model_dump(mode="json"),
        "snapshot": {
            "snapshot_id": str(detail.snapshot_id),
            "source": snapshot.source if snapshot else None,
            "transaction_count": snapshot.transaction_count if snapshot else None,
            "date_range_start": snapshot.date_range_start.isoformat() if snapshot and snapshot.date_range_start else None,
            "date_range_end": snapshot.date_range_end.isoformat() if snapshot and snapshot.date_range_end else None,
            "quality_score": snapshot.quality_score if snapshot else None,
            "metadata": snapshot.metadata if snapshot else None,
        },
    }


def export_as_json(run_id: UUID) -> str:
    return json.dumps(build_audit_payload(run_id), indent=2, default=str)


def export_as_csv(run_id: UUID) -> str:
    payload = build_audit_payload(run_id)
    detail = payload["run"]
    snapshot = payload["snapshot"]

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "field", "value"])

    writer.writerow(["meta", "exported_at", payload["exported_at"]])
    writer.writerow(["run", "run_id", detail["run_id"]])
    writer.writerow(["run", "snapshot_id", detail["snapshot_id"]])
    writer.writerow(["run", "status", detail["status"]])
    writer.writerow(["run", "started_at", detail["started_at"]])
    writer.writerow(["run", "completed_at", detail.get("completed_at") or ""])
    writer.writerow(["run", "narrative_validated", detail.get("narrative_validated")])

    writer.writerow(["snapshot", "source", snapshot.get("source") or ""])
    writer.writerow(["snapshot", "transaction_count", snapshot.get("transaction_count") or ""])
    writer.writerow(["snapshot", "date_range_start", snapshot.get("date_range_start") or ""])
    writer.writerow(["snapshot", "date_range_end", snapshot.get("date_range_end") or ""])
    writer.writerow(["snapshot", "quality_score", snapshot.get("quality_score") or ""])

    metrics = detail.get("metrics") or {}
    for key, value in metrics.items():
        writer.writerow(["metric", key, value])

    for idx, anomaly in enumerate(detail.get("anomalies") or [], start=1):
        writer.writerow(["anomaly", f"{idx}_date", anomaly.get("date")])
        writer.writerow(["anomaly", f"{idx}_description", anomaly.get("description")])
        writer.writerow(["anomaly", f"{idx}_amount", anomaly.get("amount")])
        writer.writerow(["anomaly", f"{idx}_reason", anomaly.get("reason")])

    for idx, expense in enumerate(detail.get("recurring_expenses") or [], start=1):
        writer.writerow(["recurring", f"{idx}_merchant", expense.get("merchant")])
        writer.writerow(["recurring", f"{idx}_avg_amount", expense.get("avg_amount")])
        writer.writerow(["recurring", f"{idx}_frequency_days", expense.get("frequency_days")])

    if detail.get("narrative"):
        writer.writerow(["narrative", "text", detail["narrative"]])

    return buffer.getvalue()
