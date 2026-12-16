"""Deterministic writer for status/incidents JSON, .min.json, and CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterable, Sequence

STATUS_CSV_FIELDS: tuple[str, ...] = (
    "provider",
    "name",
    "status",
    "is_available",
    "latency_ms",
    "incident_count",
    "active_incident_title",
    "degraded_components",
    "checked_at",
    "updated_at",
)

INCIDENTS_CSV_FIELDS: tuple[str, ...] = (
    "id",
    "provider",
    "title",
    "status",
    "impact",
    "started_at",
    "resolved_at",
    "updated_at",
)


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return "|".join(str(x) for x in value)
    return str(value)


def _write_json(path: Path, payload: dict[str, Any], *, compact: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    else:
        text = json.dumps(payload, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def _write_csv(path: Path, fields: Sequence[str], rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(fields)
        for row in rows:
            writer.writerow([_csv_cell(row.get(f)) for f in fields])


def build_status_payload(statuses: list[Any], *, updated_at: str, checked_at: str) -> dict[str, Any]:
    providers = [s.to_dict() if hasattr(s, "to_dict") else dict(s) for s in statuses]
    return {
        "updated_at": updated_at,
        "checked_at": checked_at,
        "count": len(providers),
        "providers": providers,
    }


def build_incidents_payload(incidents: list[Any], *, updated_at: str) -> dict[str, Any]:
    records = [i.to_dict() if hasattr(i, "to_dict") else dict(i) for i in incidents]
    return {
        "updated_at": updated_at,
        "count": len(records),
        "incidents": records,
    }


def export_status(payload: dict[str, Any], out_dir: Path) -> None:
    """Write `status.json`, `status.min.json`, and `status.csv`."""
    out_dir = Path(out_dir)
    _write_json(out_dir / "status.json", payload, compact=False)
    _write_json(out_dir / "status.min.json", payload, compact=True)
    _write_csv(out_dir / "status.csv", STATUS_CSV_FIELDS, payload.get("providers", []))


def export_incidents(payload: dict[str, Any], out_dir: Path) -> None:
    """Write `incidents.json`, `incidents.min.json`, and `incidents.csv`."""
    out_dir = Path(out_dir)
    _write_json(out_dir / "incidents.json", payload, compact=False)
    _write_json(out_dir / "incidents.min.json", payload, compact=True)
    _write_csv(out_dir / "incidents.csv", INCIDENTS_CSV_FIELDS, payload.get("incidents", []))


def export_all(
    status_payload: dict[str, Any],
    incidents_payload: dict[str, Any],
    out_dir: Path,
) -> None:
    """Export both status & incident artifacts."""
    export_status(status_payload, out_dir)
    export_incidents(incidents_payload, out_dir)