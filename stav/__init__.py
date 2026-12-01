"""Stav provider profile for Hermes Agent.

Stav (https://stav.ai) is an EU AI gateway with an OpenAI-compatible API. A
workspace policy decides where requests may run (the EU, the EEA, one
country) and Stav routes each request to a Provider Endpoint inside it. This
profile wires Hermes to it with no core changes:

  - **Model picker** — the chat models with tool calling that the key may use,
    from ``GET /v1/models`` (filtered by the workspace policy on Stav's side),
    with ``auto`` (the Smart Router) first.
  - **Reasoning** — ``reasoning_effort``, sent only to models Stav marks as
    able to reason (``stav_supports_thinking``). Stav translates the level for
    the serving endpoint; with no level set, Stav or the model decides.
  - **Context** — ``context_length`` from the same listing: the smallest window
    across the endpoints that can serve the model for this key.

The listing needs the key, so it is fetched once per process with the key
Hermes gives ``fetch_models`` or, on the request path, read through Hermes'
secret scope. Hooks on the request path read the cache only; a cold cache
warms in the background.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import threading
import urllib.request
from typing import Any

from providers import register_provider
from providers.base import ProviderProfile

__version__ = "0.1.0"

logger = logging.getLogger(__name__)

PROVIDER_ID = "stav"
API_KEY_ENV = "STAV_API_KEY"
BASE_URL_ENV = "STAV_BASE_URL"
BASE_URL = "https://api.stav.ai/v1"
ROUTER_MODEL = "auto"

# Stav takes every level of Hermes' ladder up to max and translates it per
# Provider Endpoint (https://stav.ai/docs/concepts/reasoning).
REASONING_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
_WIRE_EFFORTS = {"ultra": "max"}


def _secret(name: str) -> str | None:
    """A secret through Hermes' profile-aware scope; None when unavailable."""
    try:
        from agent.secret_scope import get_secret
    except ImportError:
        return None
    try:
        value = get_secret(name)
    except Exception:  # noqa: BLE001 - a missing secret must never break Hermes
        return None
    return value or None


def _get_models(
    base_url: str, api_key: str, timeout: float
) -> list[dict[str, Any]] | None:
    """``data`` of Stav's ``GET /v1/models`` for this key, or None on any failure."""
    req = urllib.request.Request(f"{base_url.rstrip('/')}/models")
    req.add_header("Accept", "application/json")
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("User-Agent", f"hermes-provider-stav/{__version__}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode()).get("data")
    except Exception as exc:  # noqa: BLE001 - a catalog failure must never break Hermes
        logger.debug("stav: listing models failed: %s", type(exc).__name__)
        return None
    if not isinstance(data, list):
        return None
    return [e for e in data if isinstance(e, dict) and isinstance(e.get("id"), str)]


def _is_agent_model(entry: dict[str, Any]) -> bool:
    """A chat model that can call tools (Hermes is an agent)."""
    surfaces = entry.get("stav_surfaces")
    if isinstance(surfaces, list) and surfaces and "chat" not in surfaces:
        return False
    caps = entry.get("stav_capabilities")
    if isinstance(caps, dict) and caps.get("tool_use") is False:
        return False
    return True


class _Catalog:
    """Process-wide cache of the models this key may use."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._warm_started = False
        self.models: tuple[str, ...] = ()
        self.entries: dict[str, dict[str, Any]] = {}

    def refresh(self, base_url: str, api_key: str | None, timeout: float = 8.0) -> bool:
        """Fetch the listing synchronously. False when it is unavailable."""
        if not api_key:
            return False
        data = _get_models(base_url, api_key, timeout)
        if not data:
            return False
        models = tuple(dict.fromkeys(e["id"] for e in data if _is_agent_model(e)))
        if ROUTER_MODEL not in models:
            models = (ROUTER_MODEL, *models)
        else:
            models = (ROUTER_MODEL, *(m for m in models if m != ROUTER_MODEL))
        # Swap whole objects: readers on other threads never see a partial cache.
        self.entries = {e["id"]: e for e in data}
        self.models = models
        return True

    def entry(self, model: str | None) -> dict[str, Any] | None:
        """Cached metadata for *model*. Never blocks; a cold cache warms in the background."""
        if not self.entries:
            self._warm()
            return None
        return self.entries.get(model or "")

    def _warm(self) -> None:
        with self._lock:
            if self._warm_started:
                return
            self._warm_started = True
        threading.Thread(
            target=self.refresh,
            args=(_secret(BASE_URL_ENV) or BASE_URL, _secret(API_KEY_ENV)),
            name="stav-catalog-warm",
            daemon=True,
        ).start()


_CATALOG = _Catalog()


def _supports_reasoning(model: str | None) -> bool:
    entry = _CATALOG.entry(model)
    return bool(entry and entry.get("stav_supports_thinking"))


def _wire_effort(reasoning_config: dict | None) -> str | None:
    """Map a Hermes reasoning config onto Stav's ``reasoning_effort`` values."""
    if not reasoning_config:
        return None
    if reasoning_config.get("enabled", True) is False:
        return "none"
    effort = str(reasoning_config.get("effort") or "").strip().lower()
    if not effort:
        return None
    return _WIRE_EFFORTS.get(effort, effort)


def _supported_kwargs(cls: type, kwargs: dict[str, Any]) -> dict[str, Any]:
    """Drop profile fields an older Hermes build does not define.

    An unknown dataclass field raises TypeError at import, which the plugin
    loader swallows: the provider would silently fail to register.
    """
    known = {f.name for f in dataclasses.fields(cls)}
    return {k: v for k, v in kwargs.items() if k in known}


class StavProfile(ProviderProfile):
    """Stav gateway: per-key model picker, catalog-gated reasoning, context windows."""

    def fetch_models(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 8.0,
    ) -> list[str] | None:
        """Tool-capable chat models for this key; None falls back to ``fallback_models``."""
        key = api_key or _secret(API_KEY_ENV)
        if not _CATALOG.models and not _CATALOG.refresh(
            base_url or _secret(BASE_URL_ENV) or self.base_url, key, timeout
        ):
            return None
        return list(_CATALOG.models) or None

    def default_reasoning_config(self, model: str | None = None) -> dict | None:
        # No level by default: Stav's router or the model's own default decides.
        return None

    def supported_reasoning_efforts(self, model: str | None) -> tuple[str, ...] | None:
        entry = _CATALOG.entry(model)
        if entry is None:
            return None
        return REASONING_EFFORTS if entry.get("stav_supports_thinking") else ()

    def build_api_kwargs_extras(
        self,
        *,
        reasoning_config: dict | None = None,
        model: str | None = None,
        **context: Any,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        effort = _wire_effort(reasoning_config) if _supports_reasoning(model) else None
        return {}, ({"reasoning_effort": effort} if effort else {})

    def get_model_context_length(self, model: str) -> int | None:
        entry = _CATALOG.entry(model) or {}
        window = entry.get("context_length") or entry.get("stav_context_window")
        return window if isinstance(window, int) and window > 0 else None


PROFILE_FIELDS: dict[str, Any] = {
    "name": PROVIDER_ID,
    "display_name": "Stav",
    "description": "Stav — EU AI gateway; models, region and spend follow your workspace policy",
    "signup_url": "https://stav.ai/app/connect/api-keys",
    "env_vars": (API_KEY_ENV, BASE_URL_ENV),
    "base_url": BASE_URL,
    "models_url": f"{BASE_URL}/models",
    "hostname": "api.stav.ai",
    "auth_type": "api_key",
    "api_mode": "chat_completions",
    "supports_vision": True,
    "default_aux_model": "deepseek-ai/deepseek-v4-1-flash-1017",
    # Shown only when the listing is unreachable. All verified live on Stav.
    "fallback_models": (
        ROUTER_MODEL,
        "zai-org/glm-5-2",
        "deepseek-ai/deepseek-v4-1-flash-1017",
        "moonshotai/kimi-k3-1-pro",
        "mistral-ai/mistral-small-3-2-24b-instruct-2506",
    ),
}

stav = StavProfile(**_supported_kwargs(StavProfile, PROFILE_FIELDS))

register_provider(stav)
