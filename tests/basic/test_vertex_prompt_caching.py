from unittest.mock import MagicMock, patch

from aider.models import Model


def test_vertex_ai_claude_strips_prompt_caching_beta_header():
    model = Model("vertex_ai/claude-3-5-sonnet-v2@20241022")
    model.extra_params = {
        "extra_headers": {
            "anthropic-beta": "prompt-caching-2024-07-31,pdfs-2024-09-25",
        }
    }
    captured = {}

    def fake_completion(**kwargs):
        captured.update(kwargs)
        return MagicMock()

    with patch("litellm.completion", side_effect=fake_completion):
        model.send_completion([{"role": "user", "content": "hi"}], functions=None, stream=False)

    beta = captured.get("extra_headers", {}).get("anthropic-beta", "")
    assert "prompt-caching-2024-07-31" not in beta
    assert "pdfs-2024-09-25" in beta
    # Original model.extra_params must not be mutated
    assert "prompt-caching-2024-07-31" in model.extra_params["extra_headers"]["anthropic-beta"]


def test_vertex_ai_claude_drops_empty_anthropic_beta_header():
    model = Model("vertex_ai/claude-3-5-sonnet-v2@20241022")
    model.extra_params = {
        "extra_headers": {
            "anthropic-beta": "prompt-caching-2024-07-31",
        }
    }
    captured = {}

    def fake_completion(**kwargs):
        captured.update(kwargs)
        return MagicMock()

    with patch("litellm.completion", side_effect=fake_completion):
        model.send_completion([{"role": "user", "content": "hi"}], functions=None, stream=False)

    assert "extra_headers" not in captured
