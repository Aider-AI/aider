"""Dynamic model capability discovery and caching for inference providers."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict

import requests

from aider.openrouter import OpenRouterModelManager

OFFICIAL_OPENAI_HOST = "https://api.openai.com"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"

_OPENAI_NON_CHAT_TOKENS = (
    "embedding",
    "whisper",
    "tts-",
    "dall-e",
    "moderation",
    "transcribe",
    "realtime",
    "sora",
    "davinci",
    "babbage",
    "curie",
    "ada",
)


def normalize_base_url(raw_url: str | None) -> Dict[str, str] | None:
    """Normalize a provider base URL into host_root and v1_base targets."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        return None
    no_slash = raw_url.strip().rstrip("/")
    host_root = no_slash[:-3] if no_slash.endswith("/v1") else no_slash
    return {"host_root": host_root, "v1_base": f"{host_root}/v1"}


def _parse_timestamp_ms(val) -> int | None:
    """Parse an ISO-8601 timestamp or numeric epoch into epoch milliseconds."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val * 1000) if val < 1e12 else int(val)
    if not isinstance(val, str) or not val.strip():
        return None
    try:
        ts = val.strip()
        if ts.endswith("Z"):
            ts = ts[:-1] + "+00:00"
        ts = re.sub(r"(\.\d{6})\d+", r"\1", ts)
        return int(datetime.fromisoformat(ts).timestamp() * 1000)
    except ValueError:
        return None


def _parse_ollama_models(payload: Dict, provider: str) -> Dict[str, Dict] | None:
    """Parse an Ollama /api/tags payload into canonical model info dicts."""
    items = payload.get("models")
    if not isinstance(items, list):
        return None

    parsed = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("model")
        if not name:
            continue

        caps = item.get("capabilities")
        if isinstance(caps, list):
            cap_set = set(caps)
            if "completion" not in cap_set:
                continue
            supports_tools = "tools" in cap_set
            modalities = ["text", "image"] if "vision" in cap_set else ["text"]
            supports_reasoning = "thinking" in cap_set
        else:
            supports_tools = True
            modalities = ["text"]
            supports_reasoning = False

        modified_at = _parse_timestamp_ms(item.get("modified_at"))
        info: Dict = {
            "mode": "chat",
            "name": name,
            "litellm_provider": provider,
            "input_modalities": modalities,
            "supports_vision": "image" in modalities,
            "supports_function_calling": supports_tools,
            "supports_reasoning": supports_reasoning,
            "input_cost_per_token": 0.0,
            "output_cost_per_token": 0.0,
        }
        if modified_at is not None:
            info["modified_at"] = modified_at

        ctx = item.get("context_length")
        if ctx:
            info["max_input_tokens"] = ctx
            info["max_tokens"] = ctx
            info["max_output_tokens"] = ctx

        model_id = name if name.startswith(f"{provider}/") else f"{provider}/{name}"
        parsed.append((modified_at or 0, model_id, info))

    parsed.sort(key=lambda entry: entry[0], reverse=True)
    return {model_id: info for _, model_id, info in parsed}


def _parse_openai_models(
    payload: Dict,
    provider: str,
    filter_non_chat: bool = False,
) -> Dict[str, Dict] | None:
    """Parse an OpenAI-compatible /v1/models payload into model info dicts."""
    items = payload.get("data")
    if not isinstance(items, list):
        return None

    models: Dict[str, Dict] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        raw_id = item.get("id")
        if not raw_id:
            continue
        if filter_non_chat and any(tok in raw_id.lower() for tok in _OPENAI_NON_CHAT_TOKENS):
            continue

        info: Dict = {
            "mode": "chat",
            "name": item.get("name") or raw_id,
            "litellm_provider": provider,
        }

        caps = item.get("capabilities")
        arch_mods = (item.get("architecture") or {}).get("input_modalities")
        if isinstance(arch_mods, list) and arch_mods:
            info["input_modalities"] = list(arch_mods)
            info["supports_vision"] = "image" in arch_mods
        elif isinstance(caps, list):
            modalities = ["text", "image"] if "vision" in caps else ["text"]
            info["input_modalities"] = modalities
            info["supports_vision"] = "image" in modalities

        if isinstance(caps, list):
            info["supports_function_calling"] = "tools" in caps
            info["supports_reasoning"] = ("thinking" in caps) or ("reasoning" in caps)
        else:
            if "supports_function_calling" in item:
                info["supports_function_calling"] = bool(item["supports_function_calling"])
            if "supports_reasoning" in item:
                info["supports_reasoning"] = bool(item["supports_reasoning"])

        ctx = item.get("max_model_len") or item.get("context_length")
        if ctx:
            info["max_input_tokens"] = ctx
            info["max_tokens"] = ctx
            info["max_output_tokens"] = ctx

        modified_at = _parse_timestamp_ms(item.get("modified_at") or item.get("created"))
        if modified_at is not None:
            info["modified_at"] = modified_at

        model_id = raw_id if raw_id.startswith(f"{provider}/") else f"{provider}/{raw_id}"
        models[model_id] = info

    return models


def _fetch_ollama_models(
    urls: Dict[str, str],
    timeout: float,
    verify_ssl: bool,
) -> Dict[str, Dict] | None:
    """Fetch model catalog from an Ollama /api/tags endpoint."""
    try:
        resp = requests.get(
            f"{urls['host_root']}/api/tags",
            timeout=timeout,
            verify=verify_ssl,
        )
        if resp.status_code != 200:
            return None
        return _parse_ollama_models(resp.json(), provider="ollama")
    except Exception:  # noqa: BLE001
        return None


def _fetch_openai_compatible_models(
    urls: Dict[str, str],
    timeout: float,
    verify_ssl: bool,
    api_key: str | None = None,
) -> Dict[str, Dict] | None:
    """Fetch models from an OpenAI-compatible server, probing /api/tags first."""
    is_official = urls["host_root"] == OFFICIAL_OPENAI_HOST

    if not is_official:
        try:
            probe = requests.get(
                f"{urls['host_root']}/api/tags",
                timeout=timeout,
                verify=verify_ssl,
            )
            if probe.status_code == 200:
                parsed = _parse_ollama_models(probe.json(), provider="openai")
                if parsed is not None:
                    return parsed
        except Exception:  # noqa: BLE001
            pass

    headers = {}
    key = (api_key or "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"

    try:
        resp = requests.get(
            f"{urls['v1_base']}/models",
            headers=headers,
            timeout=timeout,
            verify=verify_ssl,
        )
        if resp.status_code != 200:
            return None
        return _parse_openai_models(
            resp.json(),
            provider="openai",
            filter_non_chat=is_official,
        )
    except Exception:  # noqa: BLE001
        return None


class EndpointModelCache:
    """Disk-backed model cache for a single provider endpoint."""

    def __init__(
        self,
        provider: str,
        urls: Dict[str, str],
        ttl: float,
        timeout: float,
        fetch_fn: Callable[[], Dict[str, Dict] | None],
        cache_dir: Path | None = None,
    ) -> None:
        self.provider = provider
        self.urls = urls
        self.ttl = ttl
        self.timeout = timeout
        self.fetch_fn = fetch_fn
        self.cache_dir = cache_dir or (Path.home() / ".aider" / "caches" / "providers")
        url_hash = hashlib.sha256(urls["host_root"].encode()).hexdigest()[:12]
        self.cache_file = self.cache_dir / f"{provider}_{url_hash}.json"
        self.models: Dict[str, Dict] = {}
        self.fetched_at: float = 0.0
        self._cache_loaded = False
        self._fetched_this_session = False

    def _load_cache(self) -> None:
        if self._cache_loaded:
            return
        try:
            if self.cache_file.exists():
                data = json.loads(self.cache_file.read_text())
                if isinstance(data, dict) and isinstance(data.get("models"), dict):
                    self.models = data["models"]
                    self.fetched_at = float(data.get("fetched_at") or 0.0)
        except (OSError, ValueError):
            pass
        self._cache_loaded = True

    def _is_fresh(self) -> bool:
        return bool(self.models) and (time.time() - self.fetched_at) < self.ttl

    def refresh(self, force: bool = False) -> None:
        self._load_cache()
        if not force and self._is_fresh():
            return
        self._fetched_this_session = True
        fetched = self.fetch_fn()
        if fetched is None:
            return
        self.models = fetched
        self.fetched_at = time.time()
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            payload = {
                "fetched_at": self.fetched_at,
                "provider": self.provider,
                "base_url": self.urls["host_root"],
                "models": self.models,
            }
            self.cache_file.write_text(json.dumps(payload, indent=2))
        except OSError:
            pass

    def get_models(self) -> Dict[str, Dict]:
        self._load_cache()
        return self.models

    def lookup(self, candidates: list[str]) -> Dict:
        self._load_cache()
        if not self.models and not self._fetched_this_session:
            self.refresh(force=True)
        for key in candidates:
            if key in self.models:
                return dict(self.models[key])
        if not self._fetched_this_session:
            self.refresh(force=True)
            for key in candidates:
                if key in self.models:
                    return dict(self.models[key])
        return {}


class ProviderModelRegistry:
    """Coordinates dynamic model discovery across OpenRouter, Ollama, and OpenAI endpoints."""

    LOCAL_TTL = 60 * 5  # 5 minutes
    REMOTE_TTL = 60 * 60 * 24  # 24 hours
    OLLAMA_TIMEOUT = 1.5
    LOCAL_OPENAI_TIMEOUT = 2.0
    REMOTE_TIMEOUT = 5.0

    def __init__(self, openrouter_manager: OpenRouterModelManager | None = None) -> None:
        self.openrouter_manager = openrouter_manager or OpenRouterModelManager()
        self.verify_ssl: bool = True
        self._caches: Dict[tuple[str, str], EndpointModelCache] = {}

    def set_verify_ssl(self, verify_ssl: bool) -> None:
        self.verify_ssl = verify_ssl
        self.openrouter_manager.set_verify_ssl(verify_ssl)

    def _get_ollama_cache(self) -> EndpointModelCache | None:
        raw_url = os.environ.get("OLLAMA_API_BASE") or DEFAULT_OLLAMA_HOST
        urls = normalize_base_url(raw_url)
        if not urls:
            return None
        key = ("ollama", urls["host_root"])
        if key not in self._caches:
            self._caches[key] = EndpointModelCache(
                provider="ollama",
                urls=urls,
                ttl=self.LOCAL_TTL,
                timeout=self.OLLAMA_TIMEOUT,
                fetch_fn=lambda u=urls: _fetch_ollama_models(
                    u,
                    self.OLLAMA_TIMEOUT,
                    self.verify_ssl,
                ),
            )
        return self._caches[key]

    def _get_openai_cache(self) -> EndpointModelCache | None:
        raw_base = os.environ.get("OPENAI_API_BASE")
        api_key = (os.environ.get("OPENAI_API_KEY") or "").strip()

        if raw_base:
            urls = normalize_base_url(raw_base)
            if not urls:
                return None
            is_official = urls["host_root"] == OFFICIAL_OPENAI_HOST
            if is_official and not api_key:
                return None
        elif api_key:
            urls = normalize_base_url(OFFICIAL_OPENAI_HOST)
            is_official = True
        else:
            return None

        ttl = self.REMOTE_TTL if is_official else self.LOCAL_TTL
        timeout = self.REMOTE_TIMEOUT if is_official else self.LOCAL_OPENAI_TIMEOUT
        key = ("openai", urls["host_root"])
        if key not in self._caches:
            self._caches[key] = EndpointModelCache(
                provider="openai",
                urls=urls,
                ttl=ttl,
                timeout=timeout,
                fetch_fn=lambda u=urls, t=timeout: _fetch_openai_compatible_models(
                    u,
                    t,
                    self.verify_ssl,
                    api_key=os.environ.get("OPENAI_API_KEY"),
                ),
            )
        return self._caches[key]

    def refresh_providers(self, force: bool = False) -> None:
        """Refresh all configured providers concurrently, skipping failures."""
        tasks: list[Callable[[], None]] = []

        if (os.environ.get("OPENROUTER_API_KEY") or "").strip():
            tasks.append(lambda: self.openrouter_manager.refresh(force=force))

        ollama_cache = self._get_ollama_cache()
        if ollama_cache:
            tasks.append(lambda c=ollama_cache: c.refresh(force=force))

        openai_cache = self._get_openai_cache()
        if openai_cache:
            tasks.append(lambda c=openai_cache: c.refresh(force=force))

        if not tasks:
            return

        def _run_safe(fn: Callable[[], None]) -> None:
            try:
                fn()
            except Exception:  # noqa: BLE001
                pass

        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            list(pool.map(_run_safe, tasks))

    def get_model_info(self, model: str) -> Dict:
        """Return dynamic model info for the provider matching *model*."""
        if model.startswith("openrouter/"):
            return self.openrouter_manager.get_model_info(model)

        if model.startswith("ollama/") or model.startswith("ollama_chat/"):
            cache = self._get_ollama_cache()
            if not cache:
                return {}
            prefix, rest = model.split("/", 1)
            candidates = [f"ollama/{rest}"]
            if ":" not in rest:
                candidates.append(f"ollama/{rest}:latest")
            info = cache.lookup(candidates)
            if info and prefix == "ollama_chat":
                info["litellm_provider"] = "ollama_chat"
            return info

        if model.startswith("openai/") or "/" not in model:
            cache = self._get_openai_cache()
            if not cache:
                return {}
            rest = model[len("openai/") :] if model.startswith("openai/") else model
            return cache.lookup([f"openai/{rest}", rest])

        return {}

    def list_models(self) -> Dict[str, Dict]:
        """Return all cached models across configured providers."""
        combined: Dict[str, Dict] = {}

        ollama_cache = self._get_ollama_cache()
        if ollama_cache:
            combined.update(ollama_cache.get_models())

        openai_cache = self._get_openai_cache()
        if openai_cache:
            combined.update(openai_cache.get_models())

        if (os.environ.get("OPENROUTER_API_KEY") or "").strip() or self.openrouter_manager.content:
            combined.update(self.openrouter_manager.list_models(refresh=False))

        return combined
