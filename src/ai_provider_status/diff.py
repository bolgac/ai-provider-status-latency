"""Material change detection between two snapshots."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

DEFAULT_LATENCY_DIFF_MS = 150.0
DEFAULT_LATENCY_DIFF_PCT = 25.0


@dataclass
class DiffResult:
    """Result of comparing two snapshots."""

    changed: bool
    reasons: list[str] = field(default_factory=list)


def _latency_is_material(
    prev: Optional[float],
    curr: Optional[float],
    *,
    diff_ms: float,
    diff_pct: float,
) -> bool:
    if prev is None and curr is None:
        return False
    if prev is None or curr is None:
        return True
    abs_diff = abs(curr - prev)
    if abs_diff >= diff_ms:
        return True
    if prev > 0:
        pct = (abs_diff / prev) * 100.0
        if pct >= diff_pct:
            return True
    return False


def detect_material_changes(
    prev_status: Optional[dict[str, Any]],
    curr_status: dict[str, Any],
    prev_incidents: Optional[dict[str, Any]] = None,
    curr_incidents: Optional[dict[str, Any]] = None,
    *,
    latency_diff_ms: float = DEFAULT_LATENCY_DIFF_MS,
    latency_diff_pct: float = DEFAULT_LATENCY_DIFF_PCT,
) -> DiffResult:
    """Return whether the change between snapshots is material."""
    reasons: list[str] = []

    if not prev_status or not prev_status.get("providers"):
        return DiffResult(True, ["initial snapshot"])

    prev_map = {p["provider"]: p for p in prev_status.get("providers", []) if "provider" in p}
    curr_map = {p["provider"]: p for p in curr_status.get("providers", []) if "provider" in p}

    for slug, curr in curr_map.items():
        prev = prev_map.get(slug)
        if prev is None:
            reasons.append(f"new provider: {slug}")
            continue

        if prev.get("status") != curr.get("status"):
            reasons.append(
                f"status change for {slug}: {prev.get('status')} -> {curr.get('status')}"
            )

        if bool(prev.get("is_available")) != bool(curr.get("is_available")):
            reasons.append(
                f"availability change for {slug}: {prev.get('is_available')} -> {curr.get('is_available')}"
            )

        if _latency_is_material(
            prev.get("latency_ms"),
            curr.get("latency_ms"),
            diff_ms=latency_diff_ms,
            diff_pct=latency_diff_pct,
        ):
            reasons.append(
                f"latency change for {slug}: {prev.get('latency_ms')} -> {curr.get('latency_ms')}"
            )

        if prev.get("incident_count") != curr.get("incident_count"):
            reasons.append(
                f"incident count change for {slug}: "
                f"{prev.get('incident_count')} -> {curr.get('incident_count')}"
            )

        if prev.get("active_incident_title") != curr.get("active_incident_title"):
            reasons.append(f"active incident title change for {slug}")

    # Removed providers
    for slug in prev_map:
        if slug not in curr_map:
            reasons.append(f"provider removed: {slug}")

    # Incident-level changes
    prev_inc = (prev_incidents or {}).get("incidents", []) or []
    curr_inc = (curr_incidents or {}).get("incidents", []) or []

    prev_ids = {str(i.get("id")) for i in prev_inc}
    curr_ids = {str(i.get("id")) for i in curr_inc}

    if prev_ids != curr_ids:
        added = curr_ids - prev_ids
        removed = prev_ids - curr_ids
        if added:
            reasons.append(f"new incidents: {len(added)}")
        if removed:
            reasons.append(f"resolved/removed incidents: {len(removed)}")

    prev_by_id = {str(i.get("id")): i for i in prev_inc}
    for inc in curr_inc:
        iid = str(inc.get("id"))
        prev_i = prev_by_id.get(iid)
        if prev_i and prev_i.get("status") != inc.get("status"):
            reasons.append(f"incident status change for {iid}: {inc.get('status')}")

    return DiffResult(bool(reasons), reasons)