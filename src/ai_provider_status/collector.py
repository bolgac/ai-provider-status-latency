"""Provider status & latency collector with per-provider error isolation."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from .models import (
    IncidentRecord,
    ProviderStatus,
    normalize_status,
    parse_iso_to_utc,
    parse_rfc822_to_utc,
    utc_now_iso,
)
from .sources import ProviderSource

logger = logging.getLogger(__name__)

USER_AGENT = "ai-provider-status-latency/1.0.0 (+https://github.com/bolgac/ai-provider-status-latency)"
DEFAULT_TIMEOUT = 15.0


def _http_get_text(url: str, timeout: float, *, user_agent: str = USER_AGENT) -> str:
    """GET `url` and return the decoded UTF-8 body. Raises on network errors."""
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_get_json(url: str, timeout: float, *, user_agent: str = USER_AGENT) -> Any:
    return json.loads(_http_get_text(url, timeout, user_agent=user_agent))


def _http_probe(url: str, timeout: float, *, user_agent: str = USER_AGENT) -> tuple[Optional[float], bool]:
    """Measure latency with a lightweight GET. Any HTTP response counts as reachable.

    Returns (latency_ms, success). `latency_ms` is None on failure.
    """
    start = time.monotonic()
    req = urllib.request.Request(
        url,
        headers={"User-Agent": user_agent, "Accept": "*/*"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
        elapsed = (time.monotonic() - start) * 1000.0
        return round(elapsed, 2), True
    except urllib.error.HTTPError:
        elapsed = (time.monotonic() - start) * 1000.0
        return round(elapsed, 2), True
    except Exception:
        return None, False

_STATUSPAGE_INDICATOR_MAP = {
    "none": "operational",
    "minor": "degraded_performance",
    "major": "partial_outage",
    "critical": "major_outage",
    "maintenance": "maintenance",
}


def _fetch_statuspage_v2(source: ProviderSource, timeout: float) -> tuple[str, list[IncidentRecord], list[str]]:
    data = _http_get_json(source.status_url, timeout)
    if not isinstance(data, dict):
        raise ValueError("statuspage v2 payload must be a JSON object")

    status_obj = data.get("status") or {}
    indicator = (status_obj.get("indicator") or "none").strip().lower()
    overall = _STATUSPAGE_INDICATOR_MAP.get(indicator, normalize_status(indicator))

    incidents_raw = data.get("incidents") or []
    components_raw = data.get("components") or []

    degraded = [
        str(c.get("name"))
        for c in components_raw
        if isinstance(c, dict)
        and c.get("status")
        and str(c.get("status")).lower() != "operational"
        and c.get("name")
    ]

    incidents: list[IncidentRecord] = []
    for raw in incidents_raw:
        if not isinstance(raw, dict):
            continue
        incidents.append(
            IncidentRecord(
                id=str(raw.get("id") or ""),
                provider=source.provider,
                title=str(raw.get("name") or ""),
                status=str(raw.get("status") or "unknown"),
                impact=str(raw.get("impact") or "none"),
                started_at=parse_iso_to_utc(raw.get("created_at")),
                resolved_at=parse_iso_to_utc(raw.get("resolved_at")),
                updated_at=parse_iso_to_utc(raw.get("updated_at")) or utc_now_iso(),
            )
        )

    return overall, incidents, degraded


def _map_google_impact(status_impact: str) -> str:
    si = (status_impact or "").upper()
    if "OUTAGE" in si:
        return "major"
    if "DISRUPTION" in si:
        return "minor"
    return "none"


def _fetch_google_cloud(source: ProviderSource, timeout: float) -> tuple[str, list[IncidentRecord], list[str]]:
    data = _http_get_json(source.status_url, timeout)
    if not isinstance(data, list):
        raise ValueError("google cloud payload must be a JSON array")

    incidents: list[IncidentRecord] = []
    active: list[IncidentRecord] = []
    degraded_products: set[str] = set()

    filters = tuple(f.lower() for f in source.product_filter)

    for raw in data:
        if not isinstance(raw, dict):
            continue
        affected = raw.get("affected_products") or []
        matched_products = []
        for p in affected:
            if not isinstance(p, dict):
                continue
            title = str(p.get("title") or "")
            lower_title = title.lower()
            if not filters or any(f in lower_title for f in filters):
                matched_products.append(title)
        if filters and not matched_products:
            continue

        is_active = raw.get("end") in (None, "")
        status_impact = str(raw.get("status_impact") or "")
        impact = _map_google_impact(status_impact)

        inc_status = "investigating" if is_active else "resolved"

        record = IncidentRecord(
            id=str(raw.get("id") or raw.get("number") or ""),
            provider=source.provider,
            title=str(raw.get("external_desc") or raw.get("service_name") or "Google Cloud incident"),
            status=inc_status,
            impact=impact,
            started_at=parse_iso_to_utc(raw.get("begin")),
            resolved_at=parse_iso_to_utc(raw.get("end")),
            updated_at=parse_iso_to_utc(raw.get("modified")) or utc_now_iso(),
        )
        incidents.append(record)
        if is_active:
            active.append(record)
            for prod in matched_products:
                degraded_products.add(prod)

    if not active:
        overall = "operational"
    else:
        impacts = [i.impact for i in active]
        if "critical" in impacts:
            overall = "major_outage"
        elif "major" in impacts:
            overall = "partial_outage"
        else:
            overall = "degraded_performance"

    return overall, incidents, sorted(degraded_products)


def _xml_text(item: ET.Element, tag: str) -> str:
    el = item.find(tag)
    if el is None or el.text is None:
        return ""
    return el.text.strip()


def _fetch_rss(source: ProviderSource, timeout: float) -> tuple[str, list[IncidentRecord], list[str]]:
    xml_text = _http_get_text(source.status_url, timeout)
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError(f"invalid RSS/XML: {exc}") from exc

    now = datetime.now(timezone.utc)
    incidents: list[IncidentRecord] = []
    active: list[IncidentRecord] = []

    for item in root.findall(".//item"):
        title = _xml_text(item, "title")
        guid = _xml_text(item, "guid")
        pub_date = _xml_text(item, "pubDate")

        started_at = parse_rfc822_to_utc(pub_date)
        is_recent = False
        if started_at:
            try:
                dt = datetime.strptime(started_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                is_recent = (now - dt).total_seconds() < 24 * 3600
            except Exception:
                is_recent = False

        record = IncidentRecord(
            id=guid or title or f"rss-{len(incidents)}",
            provider=source.provider,
            title=title or "xAI status update",
            status="investigating" if is_recent else "resolved",
            impact="minor" if is_recent else "none",
            started_at=started_at,
            resolved_at=None if is_recent else started_at,
            updated_at=started_at or utc_now_iso(),
        )
        incidents.append(record)
        if is_recent:
            active.append(record)

    overall = "degraded_performance" if active else "operational"
    return overall, incidents, []


def _fetch_http_probe(source: ProviderSource, timeout: float) -> tuple[str, list[IncidentRecord], list[str]]:
    """Best-effort availability check based on the endpoint itself."""
    latency_ms, ok = _http_probe(source.status_url, timeout)
    overall = "operational" if ok else "unknown"
    return overall, [], []


def collect_provider(
    source: ProviderSource,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    checked_at: str | None = None,
    fetchers: dict[str, Callable[[ProviderSource, float], tuple[str, list[IncidentRecord], list[str]]]] | None = None,
) -> tuple[ProviderStatus, list[IncidentRecord]]:
    """Collect a single provider's status & incidents in complete isolation.

    Any exception is caught and converted to an `unknown` provider status.
    """
    now = checked_at or utc_now_iso()
    dispatch: dict[str, Callable[[ProviderSource, float], tuple[str, list[IncidentRecord], list[str]]]] = {
        "statuspage_v2": _fetch_statuspage_v2,
        "google_cloud": _fetch_google_cloud,
        "rss": _fetch_rss,
        "http_probe": _fetch_http_probe,
    }
    if fetchers:
        dispatch.update(fetchers)

    status_str = "unknown"
    incidents: list[IncidentRecord] = []
    degraded: list[str] = []
    status_fetch_ok = False

    fetcher = dispatch.get(source.source_type)
    if fetcher is None:
        logger.warning("provider %s: unknown source_type %r", source.provider, source.source_type)
    else:
        try:
            status_str, incidents, degraded = fetcher(source, timeout)
            status_fetch_ok = True
        except Exception as exc:
            logger.warning("provider %s: status fetch failed: %s", source.provider, exc)
            status_str = "unknown"
            incidents = []
            degraded = []

    # Latency & availability via probe_url (or fall back to status_url)
    probe_target = source.probe_url or source.status_url
    latency_ms, probe_ok = _http_probe(probe_target, timeout)

    is_available = probe_ok if source.probe_url else status_fetch_ok

    # For http_probe sources, status is derived from probe success
    if source.source_type == "http_probe":
        status_str = "operational" if probe_ok else "unknown"
        is_available = probe_ok

    active_incidents = [i for i in incidents if i.status != "resolved"]
    active_title = active_incidents[0].title if active_incidents else None

    provider_status = ProviderStatus(
        provider=source.provider,
        name=source.name,
        status=status_str,
        is_available=is_available,
        latency_ms=latency_ms,
        incident_count=len(active_incidents),
        active_incident_title=active_title,
        degraded_components=degraded,
        checked_at=now,
        updated_at=now,
    )
    return provider_status, incidents


def collect_all(
    sources: list[ProviderSource],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    checked_at: str | None = None,
    fetchers: dict[str, Callable[[ProviderSource, float], tuple[str, list[IncidentRecord], list[str]]]] | None = None,
) -> tuple[list[ProviderStatus], list[IncidentRecord]]:
    """Collect every provider, isolating failures per provider."""
    now = checked_at or utc_now_iso()
    all_statuses: list[ProviderStatus] = []
    all_incidents: list[IncidentRecord] = []

    for source in sources:
        try:
            status, incidents = collect_provider(
                source, timeout=timeout, checked_at=now, fetchers=fetchers
            )
        except Exception as exc:  # pragma: no cover - defensive outer guard
            logger.warning("provider %s: unexpected failure: %s", source.provider, exc)
            status = ProviderStatus(
                provider=source.provider,
                name=source.name,
                status="unknown",
                is_available=False,
                latency_ms=None,
                incident_count=0,
                active_incident_title=None,
                degraded_components=[],
                checked_at=now,
                updated_at=now,
            )
            incidents = []
        all_statuses.append(status)
        all_incidents.extend(incidents)

    return all_statuses, all_incidents