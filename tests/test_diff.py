"""Unit tests for material-change detection (unittest)."""

from __future__ import annotations

import unittest
from typing import Any

from src.ai_provider_status.diff import detect_material_changes


def _provider(
    *,
    slug: str = "openai",
    status: str = "operational",
    is_available: bool = True,
    latency_ms: float | None = 100.0,
    incident_count: int = 0,
    active_incident_title: str | None = None,
) -> dict[str, Any]:
    return {
        "provider": slug,
        "name": slug.title(),
        "status": status,
        "is_available": is_available,
        "latency_ms": latency_ms,
        "incident_count": incident_count,
        "active_incident_title": active_incident_title,
        "degraded_components": [],
        "checked_at": "2025-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
    }


def _status_payload(providers: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "updated_at": "2025-01-01T00:00:00Z",
        "checked_at": "2025-01-01T00:00:00Z",
        "count": len(providers),
        "providers": providers,
    }


class TestDetectMaterialChanges(unittest.TestCase):
    def test_initial_snapshot_always_changes(self) -> None:
        result = detect_material_changes(None, _status_payload([_provider()]))
        self.assertTrue(result.changed)
        self.assertEqual(result.reasons, ["initial snapshot"])

    def test_no_change(self) -> None:
        payload = _status_payload([_provider()])
        result = detect_material_changes(payload, payload)
        self.assertFalse(result.changed)
        self.assertEqual(result.reasons, [])

    def test_status_change_is_material(self) -> None:
        prev = _status_payload([_provider(status="operational")])
        curr = _status_payload([_provider(status="degraded_performance")])
        result = detect_material_changes(prev, curr)
        self.assertTrue(result.changed)
        self.assertTrue(any("status change" in r for r in result.reasons))

    def test_availability_flip_is_material(self) -> None:
        prev = _status_payload([_provider(is_available=True)])
        curr = _status_payload([_provider(is_available=False)])
        result = detect_material_changes(prev, curr)
        self.assertTrue(result.changed)

    def test_small_latency_jitter_is_not_material(self) -> None:
        prev = _status_payload([_provider(latency_ms=200.0)])
        curr = _status_payload([_provider(latency_ms=230.0)])
        result = detect_material_changes(prev, curr)
        self.assertFalse(result.changed)

    def test_large_absolute_latency_jump_is_material(self) -> None:
        prev = _status_payload([_provider(latency_ms=200.0)])
        curr = _status_payload([_provider(latency_ms=400.0)])
        result = detect_material_changes(prev, curr)
        self.assertTrue(result.changed)
        self.assertTrue(any("latency" in r for r in result.reasons))

    def test_large_relative_latency_jump_is_material(self) -> None:
        # 25%+ relative and < 150 ms absolute
        prev = _status_payload([_provider(latency_ms=100.0)])
        curr = _status_payload([_provider(latency_ms=130.0)])
        result = detect_material_changes(
            prev, curr, latency_diff_ms=150.0, latency_diff_pct=25.0
        )
        self.assertTrue(result.changed)

    def test_incident_count_change_is_material(self) -> None:
        prev = _status_payload([_provider(incident_count=0)])
        curr = _status_payload([_provider(incident_count=1)])
        result = detect_material_changes(prev, curr)
        self.assertTrue(result.changed)

    def test_incident_title_change_is_material(self) -> None:
        prev = _status_payload([_provider(active_incident_title=None)])
        curr = _status_payload([_provider(active_incident_title="New outage")])
        result = detect_material_changes(prev, curr)
        self.assertTrue(result.changed)

    def test_incidents_array_diff(self) -> None:
        prev_status = _status_payload([_provider()])
        curr_status = _status_payload([_provider()])

        prev_inc = {"updated_at": "x", "count": 0, "incidents": []}
        curr_inc = {
            "updated_at": "x",
            "count": 1,
            "incidents": [
                {
                    "id": "1",
                    "provider": "openai",
                    "title": "New issue",
                    "status": "investigating",
                    "impact": "minor",
                    "started_at": None,
                    "resolved_at": None,
                    "updated_at": "2025-01-01T00:00:00Z",
                }
            ],
        }
        result = detect_material_changes(prev_status, curr_status, prev_inc, curr_inc)
        self.assertTrue(result.changed)
        self.assertTrue(any("new incidents" in r for r in result.reasons))


if __name__ == "__main__":
    unittest.main()