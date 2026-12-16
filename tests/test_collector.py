"""Unit tests for collector normalization & error isolation (unittest)."""

from __future__ import annotations

import unittest
from typing import Any
from unittest.mock import patch

import src.ai_provider_status.collector as col
from src.ai_provider_status.collector import collect_all, collect_provider
from src.ai_provider_status.models import IncidentRecord, normalize_status
from src.ai_provider_status.sources import ProviderSource


def _statuspage_source() -> ProviderSource:
    return ProviderSource(
        provider="acme",
        name="Acme",
        source_type="statuspage_v2",
        status_url="https://example.test/status.json",
        probe_url="https://example.test/probe",
    )


class TestNormalizeStatus(unittest.TestCase):
    def test_aliases(self) -> None:
        cases: list[tuple[Any, str]] = [
            ("none", "operational"),
            ("minor", "degraded_performance"),
            ("major", "partial_outage"),
            ("critical", "major_outage"),
            ("maintenance", "maintenance"),
            ("weird", "unknown"),
            (None, "unknown"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_status(raw), expected)


class TestCollectProvider(unittest.TestCase):
    def test_statuspage_ok(self) -> None:
        def fake_fetch(
            source: ProviderSource, timeout: float
        ) -> tuple[str, list[IncidentRecord], list[str]]:
            return (
                "degraded_performance",
                [
                    IncidentRecord(
                        id="abc",
                        provider=source.provider,
                        title="Elevated error rate",
                        status="monitoring",
                        impact="minor",
                        started_at="2025-01-01T00:00:00Z",
                        resolved_at=None,
                        updated_at="2025-01-01T01:00:00Z",
                    )
                ],
                ["API"],
            )

        def fake_probe(url: str, timeout: float, *, user_agent: str = "") -> tuple[float, bool]:
            return 123.45, True

        with patch.object(col, "_http_probe", fake_probe):
            status, incidents = collect_provider(
                _statuspage_source(),
                timeout=1.0,
                checked_at="2025-01-01T01:00:00Z",
                fetchers={"statuspage_v2": fake_fetch},
            )

        self.assertEqual(status.provider, "acme")
        self.assertEqual(status.status, "degraded_performance")
        self.assertTrue(status.is_available)
        self.assertEqual(status.latency_ms, 123.45)
        self.assertEqual(status.incident_count, 1)
        self.assertEqual(status.active_incident_title, "Elevated error rate")
        self.assertEqual(status.degraded_components, ["API"])
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0].id, "abc")

    def test_isolates_failures(self) -> None:
        def boom(
            source: ProviderSource, timeout: float
        ) -> tuple[str, list[IncidentRecord], list[str]]:
            raise RuntimeError("network down")

        def fake_probe(url: str, timeout: float, *, user_agent: str = "") -> tuple[None, bool]:
            return None, False

        with patch.object(col, "_http_probe", fake_probe):
            status, incidents = collect_provider(
                _statuspage_source(),
                timeout=1.0,
                checked_at="2025-01-01T01:00:00Z",
                fetchers={"statuspage_v2": boom},
            )

        self.assertEqual(status.status, "unknown")
        self.assertFalse(status.is_available)
        self.assertIsNone(status.latency_ms)
        self.assertEqual(status.incident_count, 0)
        self.assertEqual(incidents, [])


class TestCollectAll(unittest.TestCase):
    def test_continues_after_failure(self) -> None:
        s1 = ProviderSource(
            provider="one",
            name="One",
            source_type="statuspage_v2",
            status_url="https://example.test/1",
            probe_url="https://example.test/1p",
        )
        s2 = ProviderSource(
            provider="two",
            name="Two",
            source_type="statuspage_v2",
            status_url="https://example.test/2",
            probe_url="https://example.test/2p",
        )

        def fetcher(
            source: ProviderSource, timeout: float
        ) -> tuple[str, list[IncidentRecord], list[str]]:
            if source.provider == "two":
                raise ValueError("broken json")
            return "operational", [], []

        def fake_probe(url: str, timeout: float, *, user_agent: str = "") -> tuple[float, bool]:
            return 10.0, True

        with patch.object(col, "_http_probe", fake_probe):
            statuses, _incidents = collect_all(
                [s1, s2],
                timeout=1.0,
                checked_at="2025-01-01T01:00:00Z",
                fetchers={"statuspage_v2": fetcher},
            )

        self.assertEqual(len(statuses), 2)
        self.assertEqual(statuses[0].provider, "one")
        self.assertEqual(statuses[0].status, "operational")
        self.assertEqual(statuses[1].provider, "two")
        self.assertEqual(statuses[1].status, "unknown")


if __name__ == "__main__":
    unittest.main()