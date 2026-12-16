"""Validation & exporter round-trip tests (unittest)."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.ai_provider_status.exporter import (
    build_incidents_payload,
    build_status_payload,
    export_all,
)
from src.ai_provider_status.models import IncidentRecord, ProviderStatus
from src.ai_provider_status.validation import (
    validate_incidents_payload,
    validate_status_payload,
)


def _sample_statuses() -> list[ProviderStatus]:
    return [
        ProviderStatus(
            provider="openai",
            name="OpenAI",
            status="operational",
            is_available=True,
            latency_ms=123.456,
            incident_count=0,
            active_incident_title=None,
            degraded_components=[],
            checked_at="2025-01-01T00:00:00Z",
            updated_at="2025-01-01T00:00:00Z",
        ),
        ProviderStatus(
            provider="anthropic",
            name="Anthropic",
            status="degraded_performance",
            is_available=True,
            latency_ms=987.65,
            incident_count=1,
            active_incident_title="Elevated latency",
            degraded_components=["API", "Chat"],
            checked_at="2025-01-01T00:00:00Z",
            updated_at="2025-01-01T00:00:00Z",
        ),
    ]


def _sample_incidents() -> list[IncidentRecord]:
    return [
        IncidentRecord(
            id="abc",
            provider="anthropic",
            title="Elevated latency",
            status="monitoring",
            impact="minor",
            started_at="2025-01-01T00:00:00Z",
            resolved_at=None,
            updated_at="2025-01-01T00:30:00Z",
        )
    ]


class TestValidation(unittest.TestCase):
    def test_status_payload_valid(self) -> None:
        payload = build_status_payload(
            _sample_statuses(),
            updated_at="2025-01-01T00:00:00Z",
            checked_at="2025-01-01T00:00:00Z",
        )
        validate_status_payload(payload)  # should not raise

    def test_incidents_payload_valid(self) -> None:
        payload = build_incidents_payload(
            _sample_incidents(), updated_at="2025-01-01T00:00:00Z"
        )
        validate_incidents_payload(payload)  # should not raise

    def test_rejects_unknown_status(self) -> None:
        payload = build_status_payload(
            _sample_statuses(),
            updated_at="2025-01-01T00:00:00Z",
            checked_at="2025-01-01T00:00:00Z",
        )
        payload["providers"][0]["status"] = "totally_bogus"
        with self.assertRaises(ValueError) as cm:
            validate_status_payload(payload)
        self.assertIn("invalid value", str(cm.exception))

    def test_rejects_count_mismatch(self) -> None:
        payload = build_status_payload(
            _sample_statuses(),
            updated_at="2025-01-01T00:00:00Z",
            checked_at="2025-01-01T00:00:00Z",
        )
        payload["count"] = 99
        with self.assertRaises(ValueError) as cm:
            validate_status_payload(payload)
        self.assertIn("count mismatch", str(cm.exception))

    def test_rejects_bad_timestamp(self) -> None:
        payload = build_status_payload(
            _sample_statuses(),
            updated_at="2025-01-01T00:00:00Z",
            checked_at="2025-01-01T00:00:00Z",
        )
        payload["providers"][0]["checked_at"] = "not-a-timestamp"
        with self.assertRaises(ValueError) as cm:
            validate_status_payload(payload)
        self.assertIn("ISO-8601", str(cm.exception))


class TestExportAll(unittest.TestCase):
    def test_writes_all_artifacts(self) -> None:
        status_payload = build_status_payload(
            _sample_statuses(),
            updated_at="2025-01-01T00:00:00Z",
            checked_at="2025-01-01T00:00:00Z",
        )
        incidents_payload = build_incidents_payload(
            _sample_incidents(), updated_at="2025-01-01T00:00:00Z"
        )

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            export_all(status_payload, incidents_payload, out)

            for name in (
                "status.json",
                "status.min.json",
                "status.csv",
                "incidents.json",
                "incidents.min.json",
                "incidents.csv",
            ):
                self.assertTrue((out / name).exists(), f"{name} missing")

            # Compact JSON must be single-line & parseable
            min_json = (out / "status.min.json").read_text(encoding="utf-8")
            self.assertNotIn("\n", min_json.strip())
            parsed = json.loads(min_json)
            self.assertEqual(parsed["count"], 2)

            # CSV structure
            with (out / "status.csv").open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 2)
            anthropic_row = next(r for r in rows if r["provider"] == "anthropic")
            self.assertEqual(anthropic_row["degraded_components"], "API|Chat")
            self.assertEqual(anthropic_row["is_available"], "true")

            with (out / "incidents.csv").open(encoding="utf-8") as fh:
                inc_rows = list(csv.DictReader(fh))
            self.assertEqual(len(inc_rows), 1)
            self.assertEqual(inc_rows[0]["id"], "abc")
            self.assertEqual(inc_rows[0]["resolved_at"], "")


if __name__ == "__main__":
    unittest.main()