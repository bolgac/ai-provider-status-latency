"""Strict structural validation matching the published JSON Schemas."""

from __future__ import annotations

import re
from typing import Any

from .models import VALID_STATUSES

_ISO_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _check_iso_z(value: Any, field: str) -> None:
    if not isinstance(value, str) or not _ISO_Z_RE.match(value):
        raise ValueError(f"{field}: expected ISO-8601 UTC string ending in Z, got {value!r}")


def _validate_provider_record(p: Any, idx: int) -> None:
    if not isinstance(p, dict):
        raise ValueError(f"providers[{idx}]: must be object")
    required = (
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
    for key in required:
        if key not in p:
            raise ValueError(f"providers[{idx}]: missing required field {key!r}")

    if not isinstance(p["provider"], str) or not p["provider"]:
        raise ValueError(f"providers[{idx}].provider: must be non-empty string")
    if not isinstance(p["name"], str):
        raise ValueError(f"providers[{idx}].name: must be string")
    if p["status"] not in VALID_STATUSES:
        raise ValueError(f"providers[{idx}].status: invalid value {p['status']!r}")
    if not isinstance(p["is_available"], bool):
        raise ValueError(f"providers[{idx}].is_available: must be boolean")

    lat = p["latency_ms"]
    if lat is not None and not isinstance(lat, (int, float)):
        raise ValueError(f"providers[{idx}].latency_ms: must be number or null")

    ic = p["incident_count"]
    if not isinstance(ic, int) or ic < 0:
        raise ValueError(f"providers[{idx}].incident_count: must be integer >= 0")

    ait = p["active_incident_title"]
    if ait is not None and not isinstance(ait, str):
        raise ValueError(f"providers[{idx}].active_incident_title: must be string or null")

    dc = p["degraded_components"]
    if not isinstance(dc, list) or not all(isinstance(x, str) for x in dc):
        raise ValueError(f"providers[{idx}].degraded_components: must be array of strings")

    _check_iso_z(p["checked_at"], f"providers[{idx}].checked_at")
    _check_iso_z(p["updated_at"], f"providers[{idx}].updated_at")


def validate_status_payload(payload: Any) -> None:
    """Raise ValueError if `payload` doesn't match status.schema.json."""
    if not isinstance(payload, dict):
        raise ValueError("status payload: must be object")

    for key in ("updated_at", "checked_at", "count", "providers"):
        if key not in payload:
            raise ValueError(f"status payload: missing required field {key!r}")

    _check_iso_z(payload["updated_at"], "updated_at")
    _check_iso_z(payload["checked_at"], "checked_at")

    if not isinstance(payload["count"], int) or payload["count"] < 0:
        raise ValueError("count: must be integer >= 0")

    providers = payload["providers"]
    if not isinstance(providers, list):
        raise ValueError("providers: must be array")
    if payload["count"] != len(providers):
        raise ValueError(f"count mismatch: count={payload['count']} len={len(providers)}")

    seen: set[str] = set()
    for i, p in enumerate(providers):
        _validate_provider_record(p, i)
        slug = p["provider"]
        if slug in seen:
            raise ValueError(f"duplicate provider slug: {slug!r}")
        seen.add(slug)


def _validate_incident_record(inc: Any, idx: int) -> None:
    if not isinstance(inc, dict):
        raise ValueError(f"incidents[{idx}]: must be object")
    required = ("id", "provider", "title", "status", "impact", "started_at", "resolved_at", "updated_at")
    for key in required:
        if key not in inc:
            raise ValueError(f"incidents[{idx}]: missing required field {key!r}")

    for key in ("id", "provider", "title", "status", "impact"):
        if not isinstance(inc[key], str):
            raise ValueError(f"incidents[{idx}].{key}: must be string")

    for key in ("started_at", "resolved_at"):
        v = inc[key]
        if v is not None:
            _check_iso_z(v, f"incidents[{idx}].{key}")

    _check_iso_z(inc["updated_at"], f"incidents[{idx}].updated_at")


def validate_incidents_payload(payload: Any) -> None:
    """Raise ValueError if `payload` doesn't match incidents.schema.json."""
    if not isinstance(payload, dict):
        raise ValueError("incidents payload: must be object")

    for key in ("updated_at", "count", "incidents"):
        if key not in payload:
            raise ValueError(f"incidents payload: missing required field {key!r}")

    _check_iso_z(payload["updated_at"], "updated_at")

    if not isinstance(payload["count"], int) or payload["count"] < 0:
        raise ValueError("count: must be integer >= 0")

    incidents = payload["incidents"]
    if not isinstance(incidents, list):
        raise ValueError("incidents: must be array")
    if payload["count"] != len(incidents):
        raise ValueError(f"count mismatch: count={payload['count']} len={len(incidents)}")

    for i, inc in enumerate(incidents):
        _validate_incident_record(inc, i)