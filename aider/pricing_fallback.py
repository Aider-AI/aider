"""Optional list-price estimates when the normal Aider cost metadata is missing."""

import os
from functools import lru_cache

# Require an explicit cloud provider so a local model with a public API name isn't billed.
_PROVIDERS = {
    "anthropic": "anthropic",
    "openai": "openai",
    "gemini": "google",
    "google": "google",
    "deepseek": "deepseek",
    "mistral": "mistral",
    "xai": "xai",
    "cohere": "cohere",
    "groq": "groq",
    "together_ai": "together",
    "fireworks_ai": "fireworks",
}


def cloud_model(model):
    name = getattr(model, "name", "")
    if not isinstance(name, str):
        return None, ""
    provider, sep, identifier = name.partition("/")
    if sep:
        return _PROVIDERS.get(provider), identifier
    return _PROVIDERS.get(model.info.get("litellm_provider")), name


@lru_cache(maxsize=4)
def _price_source(key):
    try:
        from llm_prices.integrations import PriceSource
    except ImportError:
        return None
    return PriceSource(
        key=key, base_url="https://prices.tensorust.com", channel="sdk-downstream-aider"
    )


def _value(obj, key):
    return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)


def estimate_missing_cost(model, completion):
    """Return an optional list-price estimate for a standard, uncached text response.

    Usage with provider-specific cache writes or audio is left to the native calculator.
    """
    provider, identifier = cloud_model(model)
    usage = getattr(completion, "usage", None)
    if not provider or not usage:
        return None
    cache_fields = (
        "prompt_cache_hit_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
    )
    if any(_value(usage, key) for key in cache_fields):
        return None
    prompt_details = _value(usage, "prompt_tokens_details")
    completion_details = _value(usage, "completion_tokens_details")
    if (
        _value(prompt_details, "cached_tokens")
        or _value(prompt_details, "audio_tokens")
        or _value(completion_details, "audio_tokens")
    ):
        return None
    prompt = _value(usage, "prompt_tokens")
    output = _value(usage, "completion_tokens")
    if not all(isinstance(n, int) and n >= 0 for n in (prompt, output)):
        return None
    source = _price_source(os.environ.get("AIDER_LLM_PRICES_KEY", ""))
    if source is None:
        return None
    try:
        from llm_prices import Usage

        price = source.price(identifier, provider=provider)
        cost = price.cost_usage(Usage(input=prompt, output=output)) if price else None
        return cost.total if cost is not None else None
    except (ImportError, ValueError, TypeError, OSError):
        return None
