"""
OpenRouter model metadata caching and lookup.

This module keeps a local cached copy of the OpenRouter model list
(downloaded from ``https://openrouter.ai/api/v1/models``) and exposes a
helper class that returns metadata for a given model in a format compatible
with litellm’s ``get_model_info``.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Dict

import requests


def _cost_per_token(val: str | None) -> float | None:
    """Convert a price string (USD per token) to a float."""
    if val in (None, "", "0"):
        return 0.0 if val == "0" else None
    try:
        return float(val)
    except Exception:  # noqa: BLE001
        return None


def _record_to_info(record: Dict) -> Dict:
    """Map an OpenRouter model record to an aider model.info dict."""
    top_provider = record.get("top_provider") or {}
    context_len = top_provider.get("context_length") or record.get("context_length") or None
    max_output = top_provider.get("max_completion_tokens") or context_len
    pricing = record.get("pricing") or {}

    info: Dict = {
        "mode": "chat",
        "name": record.get("name") or record.get("id"),
        "max_input_tokens": context_len,
        "max_tokens": context_len,
        "max_output_tokens": max_output,
        "input_cost_per_token": _cost_per_token(pricing.get("prompt")),
        "output_cost_per_token": _cost_per_token(pricing.get("completion")),
        "litellm_provider": "openrouter",
    }

    arch = record.get("architecture") or {}
    modalities = arch.get("input_modalities")
    if isinstance(modalities, list) and modalities:
        info["input_modalities"] = list(modalities)
        info["supports_vision"] = "image" in modalities
        info["supports_pdf_input"] = ("file" in modalities) or ("pdf" in modalities)

    supported_params = record.get("supported_parameters")
    if isinstance(supported_params, list):
        param_set = set(supported_params)
        info["supports_function_calling"] = "tools" in param_set
        info["supports_reasoning"] = bool({"reasoning", "include_reasoning"} & param_set)

    return info


class OpenRouterModelManager:
    MODELS_URL = "https://openrouter.ai/api/v1/models"
    CACHE_TTL = 60 * 60 * 24  # 24 h
    TIMEOUT = 5

    def __init__(self) -> None:
        self.cache_dir = Path.home() / ".aider" / "caches"
        self.cache_file = self.cache_dir / "openrouter_models.json"
        self.content: Dict | None = None
        self.verify_ssl: bool = True
        self._cache_loaded = False
        self._cache_fresh = False
        self._fetched_this_session = False

    # ------------------------------------------------------------------ #
    # Public API                                                         #
    # ------------------------------------------------------------------ #
    def set_verify_ssl(self, verify_ssl: bool) -> None:
        """Enable/disable SSL verification for API requests."""
        self.verify_ssl = verify_ssl

    def refresh(self, force: bool = False) -> None:
        """Refresh OpenRouter model metadata from the API if stale or forced."""
        self._load_cache()
        if force or not self.content or not self._cache_fresh:
            self._update_cache()

    def list_models(self, refresh: bool = False) -> Dict[str, Dict]:
        """Return a mapping of openrouter/<id> to normalized model info."""
        if refresh:
            self.refresh(force=True)
        else:
            self._load_cache()

        if not self.content or "data" not in self.content:
            return {}

        models = {}
        for item in self.content["data"]:
            model_id = item.get("id")
            if model_id:
                models[f"openrouter/{model_id}"] = _record_to_info(item)
        return models

    def get_model_info(self, model: str) -> Dict:
        """
        Return metadata for *model* or an empty ``dict`` when unknown.

        ``model`` should use the aider naming convention, e.g.
        ``openrouter/nousresearch/deephermes-3-mistral-24b-preview:free``.
        """
        self._ensure_content()
        record = self._find_record(model)
        if not record and not self._fetched_this_session:
            self._update_cache()
            record = self._find_record(model)
        if not record:
            return {}

        return _record_to_info(record)

    # ------------------------------------------------------------------ #
    # Internal helpers                                                   #
    # ------------------------------------------------------------------ #
    def _strip_prefix(self, model: str) -> str:
        return model[len("openrouter/") :] if model.startswith("openrouter/") else model

    def _find_record(self, model: str) -> Dict | None:
        if not self.content or "data" not in self.content:
            return None

        route = self._strip_prefix(model)

        # Consider both the exact id and id without any “:suffix”.
        candidates = {route}
        if ":" in route:
            candidates.add(route.split(":", 1)[0])

        return next((item for item in self.content["data"] if item.get("id") in candidates), None)

    def _ensure_content(self) -> None:
        self._load_cache()
        if not self.content or not self._cache_fresh:
            if not self._fetched_this_session:
                self._update_cache()

    def _load_cache(self) -> None:
        if self._cache_loaded:
            return
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            if self.cache_file.exists():
                cache_age = time.time() - self.cache_file.stat().st_mtime
                try:
                    data = json.loads(self.cache_file.read_text())
                    if isinstance(data, dict) and "data" in data:
                        self.content = data
                        self._cache_fresh = cache_age < self.CACHE_TTL
                except json.JSONDecodeError:
                    self.content = None
        except OSError:
            # Cache directory might be unwritable; ignore.
            pass

        self._cache_loaded = True

    def _update_cache(self) -> None:
        self._fetched_this_session = True
        headers = {}
        api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            response = requests.get(
                self.MODELS_URL,
                headers=headers,
                timeout=self.TIMEOUT,
                verify=self.verify_ssl,
            )
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict) and "data" in data:
                    self.content = data
                    self._cache_fresh = True
                    try:
                        self.cache_dir.mkdir(parents=True, exist_ok=True)
                        self.cache_file.write_text(json.dumps(self.content, indent=2))
                    except OSError:
                        pass  # Non-fatal if we can’t write the cache
        except Exception:  # noqa: BLE001
            # Keep any stale cached content intact on failure.
            pass
