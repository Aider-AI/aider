import os
from pathlib import Path

from aider.models import Model, ModelInfoManager
from aider.provider_models import ProviderModelRegistry, normalize_base_url


class DummyResponse:
    def __init__(self, status_code, json_data=None):
        self.status_code = status_code
        self._json_data = json_data

    def json(self):
        if isinstance(self._json_data, Exception):
            raise self._json_data
        return self._json_data


def test_normalize_base_url():
    assert normalize_base_url("http://localhost:11434") == {
        "host_root": "http://localhost:11434",
        "v1_base": "http://localhost:11434/v1",
    }
    assert normalize_base_url("http://localhost:11434/v1/") == {
        "host_root": "http://localhost:11434",
        "v1_base": "http://localhost:11434/v1",
    }
    assert normalize_base_url("  ") is None
    assert normalize_base_url(None) is None


def test_ollama_discovery_capabilities_and_filtering(monkeypatch, tmp_path):
    """Ollama /api/tags filters non-completion models and maps capabilities."""
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setenv("OLLAMA_API_BASE", "http://localhost:11434/v1")

    tags_payload = {
        "models": [
            {
                "name": "embed:latest",
                "modified_at": "2026-01-02T00:00:00Z",
                "capabilities": ["embedding"],
            },
            {
                "name": "older-text:latest",
                "modified_at": "2026-01-01T00:00:00Z",
                "capabilities": ["completion"],
            },
            {
                "name": "vision-think:latest",
                "modified_at": "2026-01-03T12:30:00.123456789Z",
                "capabilities": ["completion", "vision", "tools", "thinking"],
            },
        ]
    }

    def fake_get(url, **kwargs):
        assert url == "http://localhost:11434/api/tags"
        return DummyResponse(200, tags_payload)

    monkeypatch.setattr("requests.get", fake_get)

    registry = ProviderModelRegistry()
    registry.refresh_providers(force=True)
    listed = registry.list_models()

    assert "ollama/embed:latest" not in listed
    assert list(listed.keys()) == ["ollama/vision-think:latest", "ollama/older-text:latest"]

    vision = registry.get_model_info("ollama/vision-think")
    assert vision["supports_vision"] is True
    assert vision["supports_function_calling"] is True
    assert vision["supports_reasoning"] is True
    assert vision["input_modalities"] == ["text", "image"]

    text_only = registry.get_model_info("ollama_chat/older-text:latest")
    assert text_only["supports_vision"] is False
    assert text_only["supports_function_calling"] is False
    assert text_only["litellm_provider"] == "ollama_chat"


def test_openai_compatible_fallback_and_stale_cache(monkeypatch, tmp_path):
    """OpenAI-compatible discovery probes /api/tags, falls back to /v1/models, and caches."""
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    monkeypatch.setenv("OPENAI_API_BASE", "http://local-llm:8000/v1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs.get("headers") or {}))
        if url.endswith("/api/tags"):
            return DummyResponse(404)
        if url == "http://local-llm:8000/v1/models":
            return DummyResponse(
                200,
                {
                    "data": [
                        {
                            "id": "qwen2.5-coder-32b",
                            "max_model_len": 32768,
                        }
                    ]
                },
            )
        raise ConnectionError("unreachable")

    monkeypatch.setattr("requests.get", fake_get)

    registry = ProviderModelRegistry()
    info = registry.get_model_info("openai/qwen2.5-coder-32b")
    assert info["max_input_tokens"] == 32768
    assert info["name"] == "qwen2.5-coder-32b"
    assert ("http://local-llm:8000/v1/models", {}) in calls

    # Expire disk cache and verify offline fallback keeps cached metadata.
    cache = registry._get_openai_cache()
    old_time = cache.fetched_at - (cache.ttl + 60)
    os.utime(cache.cache_file, (old_time, old_time))

    def offline_get(*a, **k):
        raise ConnectionError("offline")

    monkeypatch.setattr("requests.get", offline_get)

    registry2 = ProviderModelRegistry()
    stale = registry2.get_model_info("openai/qwen2.5-coder-32b")
    assert stale["max_input_tokens"] == 32768


def test_metadata_precedence_and_tool_guard(monkeypatch):
    """User metadata overrides dynamic metadata, and tools are omitted when unsupported."""
    mim = ModelInfoManager()
    mim.bundled_model_metadata["ollama/custom:latest"] = {
        "max_input_tokens": 4096,
        "supports_function_calling": True,
    }
    monkeypatch.setattr(
        mim.provider_registry,
        "get_model_info",
        lambda m: (
            {
                "max_input_tokens": 16384,
                "supports_function_calling": False,
                "supports_reasoning": True,
            }
            if m == "ollama/custom:latest"
            else {}
        ),
    )

    info = mim.get_model_info("ollama/custom:latest")
    assert info["max_input_tokens"] == 16384
    assert info["supports_function_calling"] is False

    mim.local_model_metadata["ollama/custom:latest"] = {"max_input_tokens": 32768}
    info_override = mim.get_model_info("ollama/custom:latest")
    assert info_override["max_input_tokens"] == 32768
    assert info_override["supports_function_calling"] is False


def test_unknown_dynamic_model_defaults_to_diff_and_guards_tools(monkeypatch):
    """Dynamic models default to diff edit format, accept reasoning, and omit unsupported tools."""
    monkeypatch.setattr(
        "aider.models.model_info_manager.get_model_info",
        lambda m: {
            "mode": "chat",
            "max_input_tokens": 32768,
            "supports_function_calling": False,
            "supports_reasoning": True,
        },
    )

    sent_kwargs = {}

    def fake_completion(**kwargs):
        sent_kwargs.update(kwargs)
        return None

    monkeypatch.setattr("litellm.completion", fake_completion)

    model = Model("ollama/no-tools-reasoner")
    assert model.edit_format == "diff"
    assert model.use_repo_map is True
    assert "reasoning_effort" in model.accepts_settings
    assert model.missing_keys == []

    model.send_completion(
        [{"role": "user", "content": "hi"}],
        functions=[{"name": "edit", "parameters": {}}],
        stream=False,
    )
    assert "tools" not in sent_kwargs
    assert "tool_choice" not in sent_kwargs
