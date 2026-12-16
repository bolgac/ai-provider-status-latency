"""`ai-status-check` CLI – runs a single collection pass."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from . import __version__
from .collector import collect_all
from .exporter import build_incidents_payload, build_status_payload, export_all
from .models import utc_now_iso
from .sources import select_sources
from .validation import validate_incidents_payload, validate_status_payload

logger = logging.getLogger("ai_provider_status.check")


def _parse_providers(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [p.strip() for p in value.split(",") if p.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-status-check",
        description="Run a one-shot check of AI provider status & latency.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--providers",
        default=None,
        help="Comma-separated provider slugs to check (default: all).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Per-request timeout in seconds (default: 15).",
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="Directory for status.json/incidents.json/etc. (default: data).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the status payload as JSON to stdout instead of writing files.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress human-readable summary output.",
    )
    parser.add_argument(
        "--log-level",
        default="WARNING",
        help="Python logging level (default: WARNING).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.WARNING))

    slugs = _parse_providers(args.providers)
    sources = select_sources(slugs)
    if not sources:
        print(f"error: no matching providers for {args.providers!r}", file=sys.stderr)
        return 2

    checked_at = utc_now_iso()
    statuses, incidents = collect_all(sources, timeout=args.timeout, checked_at=checked_at)

    status_payload = build_status_payload(statuses, updated_at=checked_at, checked_at=checked_at)
    incidents_payload = build_incidents_payload(incidents, updated_at=checked_at)

    validate_status_payload(status_payload)
    validate_incidents_payload(incidents_payload)

    if args.json:
        print(json.dumps(status_payload, indent=2, ensure_ascii=False))
        return 0

    out_dir = Path(args.output_dir)
    export_all(status_payload, incidents_payload, out_dir)

    if not args.quiet:
        print(f"checked {len(statuses)} provider(s) at {checked_at}")
        for s in status_payload["providers"]:
            lat = "n/a" if s["latency_ms"] is None else f"{s['latency_ms']}ms"
            print(
                f"  {s['provider']:<12} {s['status']:<22} "
                f"available={str(s['is_available']).lower():<5} latency={lat}"
            )
        print(f"wrote artifacts to {out_dir.resolve()}")

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())