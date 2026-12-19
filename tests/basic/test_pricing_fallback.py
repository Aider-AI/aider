from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from aider.coders.base_coder import Coder
from aider.pricing_fallback import estimate_missing_cost


def request_usage(**extra):
    usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=500, **extra)
    return SimpleNamespace(usage=usage)


def coder_for(name, info=None):
    return SimpleNamespace(
        main_model=SimpleNamespace(name=name, info=info or {}),
        message_tokens_sent=0,
        message_tokens_received=0,
        message_cost=0.0,
        total_cost=0.0,
        io=Mock(),
        compute_costs_from_tokens=Mock(return_value=0),
    )


def test_real_bundled_estimate_is_reported_in_normal_cost_path(monkeypatch):
    pytest.importorskip("llm_prices")
    monkeypatch.delenv("AIDER_LLM_PRICES_KEY", raising=False)
    coder = coder_for("openai/gpt-4o")
    with patch("aider.coders.base_coder.litellm.completion_cost", return_value=0):
        Coder.calculate_and_show_tokens_and_cost(coder, [], request_usage())
    assert coder.total_cost == pytest.approx(0.0075)
    assert "Estimated cost:" in coder.usage_report
    coder.io.tool_warning.assert_not_called()


def test_native_cost_takes_priority():
    coder = coder_for("openai/gpt-4o", {"input_cost_per_token": 0.0001})
    with (
        patch("aider.coders.base_coder.litellm.completion_cost", return_value=0.08),
        patch(
            "aider.coders.base_coder.estimate_missing_cost",
            side_effect=AssertionError("unexpected fallback"),
        ),
    ):
        Coder.calculate_and_show_tokens_and_cost(coder, [], request_usage())
    assert coder.total_cost == pytest.approx(0.08)
    assert "Cost:" in coder.usage_report


def test_unknown_cloud_price_warns_once_and_local_model_does_not():
    coder = coder_for("openai/new-model")
    local = coder_for("ollama/gpt-4o")
    with (
        patch("aider.coders.base_coder.litellm.completion_cost", return_value=0),
        patch("aider.coders.base_coder.estimate_missing_cost", return_value=None),
    ):
        Coder.calculate_and_show_tokens_and_cost(coder, [], request_usage())
        Coder.calculate_and_show_tokens_and_cost(coder, [], request_usage())
        Coder.calculate_and_show_tokens_and_cost(local, [], request_usage())
    coder.io.tool_warning.assert_called_once()
    local.io.tool_warning.assert_not_called()
    assert coder.total_cost == 0


def test_cached_and_local_usage_are_left_unpriced():
    cloud = SimpleNamespace(name="openai/gpt-4o", info={})
    local = SimpleNamespace(name="ollama/gpt-4o", info={})
    assert (
        estimate_missing_cost(cloud, request_usage(prompt_tokens_details={"cached_tokens": 100}))
        is None
    )
    assert estimate_missing_cost(local, request_usage()) is None
