"""Explicit provider source registry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SourceType = Literal["statuspage_v2", "google_cloud", "rss", "http_probe"]


@dataclass(frozen=True)
class ProviderSource:
    """Description of how to fetch status & latency for one provider."""

    provider: str
    name: str
    source_type: SourceType
    status_url: str
    probe_url: str | None = None
    # Optional product filter for source types that expose multiple products
    # (used by the Google Cloud incidents feed).
    product_filter: tuple[str, ...] = ()


SOURCES: tuple[ProviderSource, ...] = (
    ProviderSource(
        provider="openai",
        name="OpenAI",
        source_type="statuspage_v2",
        status_url="https://status.openai.com/api/v2/summary.json",
        probe_url="https://api.openai.com/v1/models",
    ),
    ProviderSource(
        provider="anthropic",
        name="Anthropic",
        source_type="statuspage_v2",
        status_url="https://status.claude.com/api/v2/summary.json",
        probe_url="https://api.anthropic.com/v1/messages",
    ),
    ProviderSource(
        provider="google",
        name="Google Gemini / Vertex AI",
        source_type="google_cloud",
        status_url="https://status.cloud.google.com/incidents.json",
        probe_url="https://generativelanguage.googleapis.com/v1beta/models",
        product_filter=("gemini", "vertex"),
    ),
    ProviderSource(
        provider="xai",
        name="xAI",
        source_type="rss",
        status_url="https://status.x.ai/feed.xml",
        probe_url="https://api.x.ai/v1/models",
    ),
    ProviderSource(
        provider="mistral",
        name="Mistral",
        source_type="statuspage_v2",
        status_url="https://status.mistral.ai/api/v2/summary.json",
        probe_url="https://api.mistral.ai/v1/models",
    ),
    ProviderSource(
        provider="deepseek",
        name="DeepSeek",
        source_type="rss",
        status_url="https://status.deepseek.com/feed.rss",
        probe_url="https://api.deepseek.com/v1/models",
    ),
    ProviderSource(
        provider="groq",
        name="Groq",
        source_type="statuspage_v2",
        status_url="https://groqstatus.com/api/v2/summary.json",
        probe_url="https://api.groq.com/openai/v1/models",
    ),
    ProviderSource(
        provider="openrouter",
        name="OpenRouter",
        source_type="http_probe",
        status_url="https://openrouter.ai/api/v1/models",
        probe_url="https://openrouter.ai/api/v1/models",
    ),
)


def sources_by_slug() -> dict[str, ProviderSource]:
    """Return the registry keyed by provider slug."""
    return {s.provider: s for s in SOURCES}


def select_sources(slugs: list[str] | None) -> list[ProviderSource]:
    """Filter SOURCES by slug list (or return all when None/empty)."""
    if not slugs:
        return list(SOURCES)
    wanted = {s.strip().lower() for s in slugs if s.strip()}
    return [s for s in SOURCES if s.provider in wanted]