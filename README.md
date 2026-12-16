<h1 align="center">AI Provider Status &amp; Latency</h1>

<p align="center">
  <strong>Open, normalized snapshots of live status, active incidents, and measured API latency — collected in parallel from 8 major AI &amp; LLM providers.</strong><br/>
  Hourly JSON / CSV datasets for <strong>OpenAI, Anthropic, Google Gemini / Vertex AI, xAI, Mistral, DeepSeek, Groq, and OpenRouter</strong> — refreshed hourly (configurable), plus a <em>zero-dependency</em> Python library &amp; CLI you can run yourself.
</p>

<p align="center">
  <a href="https://github.com/bolgac/ai-provider-status-latency/commits/main">
    <img alt="Last Commit" src="https://img.shields.io/github/last-commit/bolgac/ai-provider-status-latency?style=for-the-badge&logo=git">
  </a>
  <img alt="Automated Sync" src="https://img.shields.io/badge/sync-hourly%20automated-brightgreen?style=for-the-badge&logo=githubactions">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="8 AI Providers" src="https://img.shields.io/badge/AI%20providers-8-blueviolet?style=for-the-badge">
  <a href="./LICENSE">
    <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue?style=for-the-badge">
  </a>
</p>

<p align="center">
  <a href="#-why-this-project-exists">Why This Exists</a> ·
  <a href="#-provider-coverage">Provider Coverage</a> ·
  <a href="#-datasets">Datasets</a> ·
  <a href="#-schema">Schema</a> ·
  <a href="#-quickstart">Quickstart</a> ·
  <a href="#-standalone-cli">Standalone CLI</a> ·
  <a href="#-support--donations">Donate</a> ·
  <a href="#-contributing">Contributing</a>
</p>

---

## ✨ Why This Project Exists

Every AI provider exposes its status in a different shape: OpenAI and Anthropic use Statuspage v2, Google Cloud uses its own incidents JSON, xAI and DeepSeek publish RSS feeds, and others need a lightweight reachability probe. Incident severities, component statuses, and availability indicators are not normalized between them — and even when the status page says "operational," it does not tell you whether the **real API endpoint** is reachable right now or how slow it is.

This repository publishes an automated, diff-tracked status archive that is:

- **Consistent**: every provider is normalized into a single canonical shape with `status`, `is_available`, `latency_ms`, `incident_count`, `active_incident_title`, and `degraded_components`.
- **Parallel**: all 8 providers are checked **independently** on every run. One provider timing out, returning invalid JSON/XML, or blocking a probe never aborts the rest of the run.
- **Broad yet focused**: covers **OpenAI, Anthropic, Google Gemini / Vertex AI, xAI, Mistral, DeepSeek, Groq, and OpenRouter** across status, incidents, and real-endpoint latency.
- **Deterministic**: UTC ISO-8601 timestamps ending in `Z`, latency rounded to 2 decimals, and updates that only commit **real changes** — no empty or noisy commits.
- **Self-contained**: includes a standalone CLI fetcher built on the Python standard library with **zero runtime dependencies**.

---

## 🔄 Provider Coverage

The published datasets are maintained by an automated pipeline that queries **every provider in parallel**, with per-provider error isolation, explicit timeouts, and a custom `User-Agent`.

- **Parallel primaries, not fallback** — every provider record is produced side-by-side. If one fails, it is logged with `status: "unknown"` and the run continues.
- **Status + latency are separated** — `status` and `incidents` are read from the official status feed (`status_url`), while `latency_ms` and `is_available` are measured against the **real API endpoint** (`probe_url`). A provider can be *"status: operational" but "is_available: false"* — and vice versa — and both signals are preserved.
- **No API keys required** — probes accept any HTTP response (including `401/403/404`) as *reachable*, so latency can be measured without paid credentials.
- **Diff-tracked publishing** — snapshots are only written and committed when a material change occurs (status flip, incident count/title change, availability flip, or a latency shift ≥ 150 ms / ≥ 25%).

**Cadence:** hourly by default (`SCHEDULER_INTERVAL_MINUTES=60`), configurable.

### Per-Provider Sources

| Provider | Slug | Source Type | Status URL | Probe URL |
| :--- | :--- | :--- | :--- | :--- |
| **OpenAI** | `openai` | Statuspage v2 | `status.openai.com/api/v2/summary.json` | `api.openai.com/v1/models` |
| **Anthropic** | `anthropic` | Statuspage v2 | `status.claude.com/api/v2/summary.json` | `api.anthropic.com/v1/messages` |
| **Google Gemini / Vertex AI** | `google` | Google Cloud incidents JSON (Gemini/Vertex filtered) | `status.cloud.google.com/incidents.json` | `generativelanguage.googleapis.com/v1beta/models` |
| **xAI** | `xai` | RSS | `status.x.ai/feed.xml` | `api.x.ai/v1/models` |
| **Mistral** | `mistral` | Statuspage v2 | `status.mistral.ai/api/v2/summary.json` | `api.mistral.ai/v1/models` |
| **DeepSeek** | `deepseek` | RSS | `status.deepseek.com/feed.rss` | `api.deepseek.com/v1/models` |
| **Groq** | `groq` | Statuspage v2 | `groqstatus.com/api/v2/summary.json` | `api.groq.com/openai/v1/models` |
| **OpenRouter** | `openrouter` | HTTP probe | `openrouter.ai/api/v1/models` | `openrouter.ai/api/v1/models` |

### Canonical Status Values

Every provider is normalized into one of the following values, regardless of the upstream indicator:

| Status | Meaning |
| :--- | :--- |
| `operational` | All systems normal |
| `degraded_performance` | Minor / elevated error rate |
| `partial_outage` | Major impact on some services |
| `major_outage` | Critical / full outage |
| `maintenance` | Planned maintenance window |
| `unknown` | Status could not be fetched or parsed |

---

## 📦 Datasets

### Direct Endpoints

| File | Format | Raw URL | Best For |
| :--- | :--- | :--- | :--- |
| `data/status.json` | Pretty JSON | [`raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json) | Humans, inspection, diffing |
| `data/status.min.json` | Minified JSON | [`…/data/status.min.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.min.json) | Fast downloads, lightweight clients |
| `data/status.csv` | CSV | [`…/data/status.csv`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.csv) | Spreadsheets, pandas, SQL/BI import |
| `data/incidents.json` | Pretty JSON | [`…/data/incidents.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/incidents.json) | Active &amp; recent incidents |
| `data/incidents.min.json` | Minified JSON | [`…/data/incidents.min.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/incidents.min.json) | Fast downloads |
| `data/incidents.csv` | CSV | [`…/data/incidents.csv`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/incidents.csv) | Spreadsheets, pandas |
| `schema/status.schema.json` | JSON Schema (2020-12) | [`…/schema/status.schema.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/schema/status.schema.json) | Validation of `status.*` |
| `schema/incidents.schema.json` | JSON Schema (2020-12) | [`…/schema/incidents.schema.json`](https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/schema/incidents.schema.json) | Validation of `incidents.*` |

### Tracked Providers

Each provider is recorded **once per snapshot** in `status.*`, and can have **0 or more active incidents** in `incidents.*`.

| Provider | JSON `provider` | Data available |
| :--- | :--- | :--- |
| **OpenAI** | `openai` | status, availability, latency, incident count + title, degraded components |
| **Anthropic** | `anthropic` | same |
| **Google Gemini / Vertex AI** | `google` | same (filtered to Gemini / Vertex products) |
| **xAI** | `xai` | same (RSS-derived) |
| **Mistral** | `mistral` | same |
| **DeepSeek** | `deepseek` | same (RSS-derived) |
| **Groq** | `groq` | same |
| **OpenRouter** | `openrouter` | status (probe-derived), availability, latency |

---

## 📐 Schema

### `status.json` envelope

```json
{
  "updated_at": "2026-12-05T20:00:00Z",
  "checked_at": "2026-12-05T20:00:00Z",
  "count": 8,
  "providers": [
    /* ... */
  ]
}
```

Each provider record:

| Field | Type | Nullable | Description | Example |
| :--- | :--- | :--- | :--- | :--- |
| `provider` | string (slug) | no | Stable provider slug | `"openai"` |
| `name` | string | no | Human-readable name | `"OpenAI"` |
| `status` | enum | no | Canonical status (see table above) | `"operational"` |
| `is_available` | boolean | no | Real endpoint reachability | `true` |
| `latency_ms` | number \| null | yes | Measured RTT in milliseconds (2 decimals) | `224.39` |
| `incident_count` | integer (≥ 0) | no | Count of active / unresolved incidents | `0` |
| `active_incident_title` | string \| null | yes | Title of the primary active incident | `"Elevated error rate"` |
| `degraded_components` | array of strings | no | Non-operational component names (pipe-separated in CSV) | `["API", "Chat"]` |
| `checked_at` | ISO-8601 UTC `Z` | no | When this record was collected | `"2026-12-05T20:00:00Z"` |
| `updated_at` | ISO-8601 UTC `Z` | no | When this record was last changed | `"2026-12-05T20:00:00Z"` |

### `incidents.json` envelope

```json
{
  "updated_at": "2026-12-05T20:00:00Z",
  "count": 1,
  "incidents": [
    /* ... */
  ]
}
```

Each incident record:

| Field | Type | Nullable | Description | Example |
| :--- | :--- | :--- | :--- | :--- |
| `id` | string | no | Upstream incident identifier | `"abc123"` |
| `provider` | string (slug) | no | Owning provider slug | `"anthropic"` |
| `title` | string | no | Incident title | `"Elevated latency"` |
| `status` | string | no | `investigating` \| `identified` \| `monitoring` \| `resolved` | `"monitoring"` |
| `impact` | string | no | `none` \| `minor` \| `major` \| `critical` | `"minor"` |
| `started_at` | ISO-8601 UTC `Z` \| null | yes | Incident start | `"2026-12-05T19:42:00Z"` |
| `resolved_at` | ISO-8601 UTC `Z` \| null | yes | Resolution time, or `null` if active | `null` |
| `updated_at` | ISO-8601 UTC `Z` | no | Last upstream update | `"2026-12-05T19:55:00Z"` |

Notes:
- `null` in JSON is `""` (empty string) in CSV.
- `latency_ms` is rounded to 2 decimals; `null` when the probe failed.
- `degraded_components` is a JSON array but a **pipe-separated string** in CSV (`API|Chat`).
- `is_available` is a real boolean in JSON and `true` / `false` in CSV.

### Example Status Record

```json
{
  "provider": "anthropic",
  "name": "Anthropic",
  "status": "degraded_performance",
  "is_available": true,
  "latency_ms": 187.42,
  "incident_count": 1,
  "active_incident_title": "Elevated latency",
  "degraded_components": ["API", "Chat"],
  "checked_at": "2026-12-05T20:00:00Z",
  "updated_at": "2026-12-05T20:00:00Z"
}
```

---

## 🚀 Quickstart

### Python (standard library only)

```python
import json
import urllib.request

URL = "https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json"

with urllib.request.urlopen(URL, timeout=30) as resp:
    payload = json.loads(resp.read().decode("utf-8"))

print(f"snapshot: {payload['checked_at']}  providers: {payload['count']}")

for p in payload["providers"]:
    lat = "n/a" if p["latency_ms"] is None else f"{p['latency_ms']}ms"
    flag = "OK" if p["status"] == "operational" and p["is_available"] else "ISSUE"
    print(
        f"{p['provider']:12s} | {p['status']:20s} | "
        f"avail={str(p['is_available']).lower():5s} | "
        f"lat={lat:>9s} | incidents={p['incident_count']} | {flag}"
    )
```

### JavaScript / Node.js 18+ (`fetch`)

```javascript
const URL = "https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json";
const res = await fetch(URL);
const data = await res.json();

console.table(
  data.providers.map(({ provider, status, is_available, latency_ms, incident_count }) => ({
    provider,
    status,
    available: is_available,
    latency_ms,
    incidents: incident_count,
  }))
);

const issues = data.providers.filter(
  (p) => p.status !== "operational" || !p.is_available
);
console.log("providers with issues:", issues.map((p) => p.provider));
```

### cURL + jq

Only providers with issues (non-operational or unreachable):

```bash
curl -sS https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json \
  | jq -r '
      .providers[]
      | select(.status != "operational" or (.is_available | not))
      | [.provider, .status, (.is_available | tostring), (.latency_ms | tostring), .active_incident_title // ""]
      | @tsv
    ' \
  | column -t -s $'\t'
```

Latency leaderboard (fastest → slowest, currently reachable):

```bash
curl -sS https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json \
  | jq -r '
      .providers
      | map(select(.latency_ms != null))
      | sort_by(.latency_ms)
      | .[]
      | [.provider, .latency_ms, .status]
      | @tsv
    ' \
  | column -t -s $'\t'
```

Full table of `status.json`:

```bash
curl -sS https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/status.json \
  | jq -r '
      (.providers[0] | ["provider", "status", "is_available", "latency_ms", "incident_count", "active_incident_title"]),
      (.providers[]
       | [.provider, .status, (.is_available | tostring), (.latency_ms | tostring), (.incident_count | tostring), (.active_incident_title // "")])
      | @csv
    ' \
  | column -t -s ','
```

Active incidents across all providers:

```bash
curl -sS https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data/incidents.json \
  | jq -r '
      .incidents[]
      | select(.status != "resolved")
      | [.provider, .status, .impact, .title, .started_at // ""]
      | @tsv
    ' \
  | column -t -s $'\t'
```

---

## 🛠️ Standalone CLI

This repository ships a **zero-dependency** CLI built on the Python standard library. No server, no database, no `.env`, no paid API keys — just run a snapshot yourself on your machine or in CI.

```bash
git clone https://github.com/bolgac/ai-provider-status-latency.git
cd ai-provider-status-latency
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -e .

# Check all 8 providers, write artifacts to data/
ai-status-check --providers openai,anthropic,google,xai,mistral,deepseek,groq,openrouter --timeout 15 --output-dir data

# Check just a couple of providers
ai-status-check --providers openai,anthropic --timeout 10

# Print the snapshot as JSON (no files written)
ai-status-check --providers openai --json

# Inspect local snapshots
ai-status --local --entity status
ai-status --local --entity status --only-issues
ai-status --local --entity status --provider openai
ai-status --local --entity incidents --only-issues

# Inspect a remote snapshot (any mirror hosting data/*.json)
ai-status --url https://raw.githubusercontent.com/bolgac/ai-provider-status-latency/main/data --entity status --only-issues
```

Without installing (from a checkout):

```bash
# Windows PowerShell:
$env:PYTHONPATH = "src"
python -m ai_provider_status.check --providers openai --timeout 15

# macOS / Linux:
PYTHONPATH=src python -m ai_provider_status.check --providers openai --timeout 15
```

Each run produces:
- `data/status.json`, `data/status.min.json`, `data/status.csv`
- `data/incidents.json`, `data/incidents.min.json`, `data/incidents.csv`
- Validated against `schema/status.schema.json` and `schema/incidents.schema.json` before writing.

### Running Tests

```bash
python -m unittest discover -s tests -v
```

### Library usage (from Python)

```python
from ai_provider_status.sources import select_sources
from ai_provider_status.collector import collect_all
from ai_provider_status.exporter import (
    build_status_payload, build_incidents_payload,
)

sources = select_sources(["openai", "anthropic"])
statuses, incidents = collect_all(sources, timeout=15.0)

status_payload = build_status_payload(
    statuses,
    updated_at=statuses[0].checked_at,
    checked_at=statuses[0].checked_at,
)
for p in status_payload["providers"]:
    print(p["provider"], p["status"], p["latency_ms"])
```

---

## 💖 Support & Donations

This project is open-source under the MIT license and supported by community contributions. Donations help cover infrastructure, bandwidth, and maintenance.

- ⭐ **[GitHub Sponsors](https://github.com/sponsors/bolgac)** — recurring support
- ☕ **[Buy Me a Coffee](https://www.buymeacoffee.com/bolgac)**

### Crypto (multi-network)

| Network / Asset | Address |
| :--- | :--- |
| **BTC (Bitcoin)** | `3FiGD5moqSctBY93h11H3TvPncWLCe5up5` |
| **USDT / USDC — BEP20 (BSC)** | `0xac25c934e64a95ba38a5ca2c8ca149c8bf13eaa3` |
| **USDT / USDC — ERC20 (Ethereum)** | `0xac25c934e64a95ba38a5ca2c8ca149c8bf13eaa3` |
| **USDT — TRC20 (Tron)** | `T9zmkRHR49PKNgi2GvFReWzoX6mxvXwCwQ` |
| **SOL (Solana)** | `E5ap3b8C8hDi8rssmnoosMLer3nRefzaEJQYRW4LdkgE` |

> ⚠️ Always double-check the network before sending. Sending funds on an unsupported network can result in permanent loss.

Sponsors (with permission) may be listed in project updates or release notes.

---

## 🤝 Contributing

Found a data discrepancy, an endpoint change, or want to add a new AI provider?

1. **[Open an Issue](https://github.com/bolgac/ai-provider-status-latency/issues/new)** including `provider`, `checked_at`, the observed vs. expected `status` / `latency_ms`, and — if relevant — the raw upstream response.
2. **Or [open a PR](https://github.com/bolgac/ai-provider-status-latency/pulls)** with clean, tested changes that pass schema validation and unit tests.
3. For **new providers** (add a `ProviderSource` in `sources.py`), **new source types**, or **schema changes**, please **[open an Issue](https://github.com/bolgac/ai-provider-status-latency/issues/new)** first so we can discuss normalization and reliability.

All contributors are expected to follow the **[Contributor Covenant](https://www.contributor-covenant.org/)**.

---

## 📄 License

**[MIT](LICENSE)** © [bolgac](https://github.com/bolgac).  
Published datasets and code in this repository are available under the MIT License.

---
<p align="center">
  <sub>Built by <strong>ByteArch</strong> · bolgac</sub>
</p>