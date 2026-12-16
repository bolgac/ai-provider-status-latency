"""`ai-status` CLI – inspect local or remote snapshots."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__
from .models import VALID_STATUSES

USER_AGENT = "ai-provider-status-latency/1.0.0 (+cli)"

_HEALTHY = {"operational"}


def _load_local(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_remote(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _print_providers_table(payload: dict[str, Any], *, only_issues: bool) -> None:
    print(f"updated_at: {payload.get('updated_at')}  count: {payload.get('count')}")
    header = f"{'provider':<12} {'status':<22} {'avail':<6} {'latency':<10} {'incidents':<10} title"
    print(header)
    print("-" * len(header))
    for p in payload.get("providers", []):
        if only_issues and p.get("status") in _HEALTHY and p.get("is_available"):
            continue
        lat = "n/a" if p.get("latency_ms") is None else f"{p['latency_ms']}ms"
        title = p.get("active_incident_title") or ""
        print(
            f"{p.get('provider', ''):<12} "
            f"{p.get('status', ''):<22} "
            f"{str(p.get('is_available', False)).lower():<6} "
            f"{lat:<10} "
            f"{p.get('incident_count', 0):<10} "
            f"{title}"
        )


def _print_incidents_table(payload: dict[str, Any], *, only_issues: bool) -> None:
    print(f"updated_at: {payload.get('updated_at')}  count: {payload.get('count')}")
    header = f"{'provider':<12} {'status':<12} {'impact':<10} {'id':<24} title"
    print(header)
    print("-" * len(header))
    for i in payload.get("incidents", []):
        if only_issues and i.get("status") == "resolved":
            continue
        print(
            f"{i.get('provider', ''):<12} "
            f"{i.get('status', ''):<12} "
            f"{i.get('impact', ''):<10} "
            f"{str(i.get('id', ''))[:24]:<24} "
            f"{i.get('title', '')}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-status",
        description="Inspect AI provider status & incident snapshots.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    src = parser.add_mutually_exclusive_group()
    src.add_argument("--local", action="store_true", help="Read from local data/ dir (default).")
    src.add_argument("--url", default=None, help="Read from a remote URL.")

    parser.add_argument(
        "--entity",
        choices=("status", "incidents"),
        default="status",
        help="Which snapshot to display (default: status).",
    )
    parser.add_argument(
        "--provider",
        default=None,
        help="Filter to a single provider slug.",
    )
    parser.add_argument(
        "--only-issues",
        action="store_true",
        help="Only show non-operational providers / non-resolved incidents.",
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Local data directory when using --local (default: data).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="HTTP timeout for --url (default: 15).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print raw JSON to stdout.",
    )
    return parser


def _fetch_payload(args: argparse.Namespace) -> dict[str, Any]:
    filename = f"{args.entity}.json"
    if args.url:
        base = args.url.rstrip("/")
        url = f"{base}/{filename}"
        return _load_remote(url, args.timeout)
    return _load_local(Path(args.data_dir) / filename)


def _filter(payload: dict[str, Any], entity: str, provider: str | None) -> dict[str, Any]:
    if not provider:
        return payload
    key = "providers" if entity == "status" else "incidents"
    items = [x for x in payload.get(key, []) if x.get("provider") == provider]
    out = dict(payload)
    out[key] = items
    out["count"] = len(items)
    return out


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        payload = _fetch_payload(args)
    except FileNotFoundError:
        print(
            f"error: local snapshot not found. Run `ai-status-check` first "
            f"(or pass --url).",
            file=sys.stderr,
        )
        return 1
    except urllib.error.URLError as exc:
        print(f"error: could not fetch snapshot: {exc}", file=sys.stderr)
        return 1

    payload = _filter(payload, args.entity, args.provider)

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if args.entity == "status":
        _print_providers_table(payload, only_issues=args.only_issues)
    else:
        _print_incidents_table(payload, only_issues=args.only_issues)
    return 0


if __name__ == "__main__":
    sys.exit(main())