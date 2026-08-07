import csv
import io
import json
from datetime import datetime
from uuid import UUID

from app.services.extraction_pipeline import get_run_detail


def build_audit_payload(run_id: UUID) -> dict:
    detail = get_run_detail(run_id)
    if not detail:
        raise ValueError("Extraction run not found")
    return {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "run": detail.model_dump(mode="json"),
    }


def export_as_json(run_id: UUID) -> str:
    return json.dumps(build_audit_payload(run_id), indent=2, default=str)


def export_as_csv(run_id: UUID) -> str:
    payload = build_audit_payload(run_id)
    detail = payload["run"]
    extracted = detail.get("extracted_data") or {}

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["section", "field", "value"])
    writer.writerow(["meta", "exported_at", payload["exported_at"]])
    writer.writerow(["run", "run_id", detail["run_id"]])
    writer.writerow(["run", "document_type", detail.get("document_type") or ""])
    writer.writerow(["run", "status", detail["status"]])
    writer.writerow(["run", "validated", detail.get("extraction_validated")])

    def write_nested(prefix: str, obj: object) -> None:
        if obj is None:
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                write_nested(f"{prefix}.{k}" if prefix else k, v)
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                write_nested(f"{prefix}[{i}]", item)
        else:
            writer.writerow(["extracted", prefix, obj])

    write_nested("", extracted)
    return buffer.getvalue()
