---
parent: Connecting to LLMs
nav_order: 520
---

# Kie AI

Aider can connect to [Kie AI](https://kie.ai/) models across OpenAI-compatible Chat Completions, OpenAI/xAI Responses, and Anthropic Messages endpoints using a single API key from [kie.ai/api-key](https://kie.ai/api-key).

First, install aider:

{% include install.md %}

## OpenAI-compatible Chat Completions (Gemini models)

Kie AI serves Gemini models on model-scoped OpenAI-compatible endpoints (`https://api.kie.ai/<model>-openai/v1`):

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://api.kie.ai/gemini-4-neon-openai/v1
export OPENAI_API_KEY=<your-kie-api-key>

# Windows:
setx OPENAI_API_BASE https://api.kie.ai/gemini-4-neon-openai/v1
setx OPENAI_API_KEY <your-kie-api-key>
# ... restart shell after setx commands
```

Run aider with the `openai/` prefix:

```bash
cd /to/your/project
aider --model openai/gemini-4-neon
```

## OpenAI and xAI Responses models (`gpt-*`, `grok-*`)

Kie AI serves OpenAI and xAI models on native `/responses` endpoints (`https://api.kie.ai/openai/v1` and `https://api.kie.ai/xai/v1`). Connect via LiteLLM's `openai/responses/` prefix:

```bash
export OPENAI_API_BASE=https://api.kie.ai/openai/v1
export OPENAI_API_KEY=<your-kie-api-key>

aider --model openai/responses/gpt-6.1-sol
```

For xAI Grok models, set `OPENAI_API_BASE=https://api.kie.ai/xai/v1` and pass `openai/responses/grok-4-5` (or another active ID from `GET https://api.kie.ai/xai/v1/models`). If you run aider with `--no-stream`, add `extra_body: { stream: false }` under `extra_params` in `.aider.model.settings.yml`.

## Anthropic Messages models (`claude-*`)

Kie AI's Anthropic Messages endpoint (`https://api.kie.ai/anthropic`) authenticates with `Authorization: Bearer <key>`. Set `ANTHROPIC_API_BASE` and `ANTHROPIC_API_KEY`, and pass the Bearer header in `.aider.model.settings.yml`:

```bash
export ANTHROPIC_API_BASE=https://api.kie.ai/anthropic
export ANTHROPIC_API_KEY=<your-kie-api-key>
```

```yaml
# .aider.model.settings.yml
- name: anthropic/claude-sonnet-4-6
  edit_format: diff
  extra_params:
    extra_headers:
      Authorization: Bearer <your-kie-api-key>
```

Then start aider:

```bash
aider --model anthropic/claude-sonnet-4-6
```

## Listing active model IDs

Query the authenticated catalog endpoints with your key:

```bash
curl -s https://api.kie.ai/openai/v1/models -H "Authorization: Bearer $KIE_API_KEY" | jq -r '.data[].id'
curl -s https://api.kie.ai/xai/v1/models -H "Authorization: Bearer $KIE_API_KEY" | jq -r '.data[].id'
curl -s https://api.kie.ai/anthropic/v1/models -H "Authorization: Bearer $KIE_API_KEY" | jq -r '.data[].id'
```

See [Kie AI documentation](https://docs.kie.ai/), [model warnings](warnings.html), and [Advanced model settings](/docs/config/adv-model-settings.html) for configuring context window limits on unfamiliar model IDs.
