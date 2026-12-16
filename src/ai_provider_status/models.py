"""Normalized data models and shared helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Optional

VALID_STATUSES: tuple[str, ...] = (
    "operational",
    "degraded_performance",
    "partial_outage",
    "major_outage",
    "maintenance",
    "unknown",
)

_ISO_Z_RE = re.compile(r"Z$")


def utc_now_iso() -> str:
    """Return the current UTC time as `YYYY-MM-DDTHH:MM:SSZ`."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_to_utc(value: Optional[str]) -> Optional[str]:
    """Normalize an arbitrary ISO-8601 timestamp to a UTC `...Z` string."""
    if not value:
        return None
    try:
        s = value.strip()
        if _ISO_Z_RE.search(s):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def parse_rfc822_to_utc(value: Optional[str]) -> Optional[str]:
    """Parse an RFC-822 / RFC-2822 date (RSS `pubDate`) into UTC `...Z`."""
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def normalize_status(raw: Optional[str]) -> str:
    """Map an arbitrary indicator string to a canonical status."""
    if not raw:
        return "unknown"
    key = raw.strip().lower().replace(" ", "_")
    aliases = {
        "none": "operational",
        "ok": "operational",
        "up": "operational",
        "online": "operational",
        "operational": "operational",
        "minor": "degraded_performance",
        "degraded": "degraded_performance",
        "degraded_performance": "degraded_performance",
        "major": "partial_outage",
        "partial_outage": "partial_outage",
        "critical": "major_outage",
        "major_outage": "major_outage",
        "outage": "major_outage",
        "maintenance": "maintenance",
        "under_maintenance": "maintenance",
    }
    return aliases.get(key, "unknown")


@dataclass
class ProviderStatus:
    """Normalized status snapshot for a single AI provider."""

    provider: str
    name: str
    status: str
    is_available: bool
    latency_ms: Optional[float]
    incident_count: int
    active_incident_title: Optional[str]
    degraded_components: list[str]
    checked_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "name": self.name,
            "status": self.status,
            "is_available": bool(self.is_available),
            "latency_ms": None if self.latency_ms is None else round(float(self.latency_ms), 2),
            "incident_count": int(self.incident_count),
            "active_incident_title": self.active_incident_title,
            "degraded_components": list(self.degraded_components),
            "checked_at": self.checked_at,
            "updated_at": self.updated_at,
        }


@dataclass
class IncidentRecord:
    """Normalized incident record."""

    id: str
    provider: str
    title: str
    status: str
    impact: str
    started_at: Optional[str]
    resolved_at: Optional[str]
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "provider": self.provider,
            "title": self.title,
            "status": self.status,
            "impact": self.impact,
            "started_at": self.started_at,
            "resolved_at": self.resolved_at,
            "updated_at": self.updated_at,
        }