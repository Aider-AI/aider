---
parent: Connecting to LLMs
nav_order: 500
---

# Wireseal

Aider can connect to models routed through [Wireseal](https://wireseal.dev/),
an open-source AI gateway ([github.com/arshiaxbt/wireseal](https://github.com/arshiaxbt/wireseal))
exposing OpenAI-compatible (`/v1/chat/completions`, `/v1/responses`), Anthropic-compatible
(`/v1/messages`), and `/v1/models` endpoints with optional Ed25519 receipts.

You'll need a [Wireseal API key](https://wireseal.dev/keys) (or a self-hosted gateway instance).

First, install aider:

{% include install.md %}

Then configure your Wireseal endpoint and API key:

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://api.wireseal.dev/v1
export OPENAI_API_KEY=<your-wireseal-api-key>

# Windows:
setx OPENAI_API_BASE https://api.wireseal.dev/v1
setx OPENAI_API_KEY <your-wireseal-api-key>
# ... restart shell after setx commands
```

Start working with aider using the `openai/` prefix with any model or routing alias listed at
[`https://api.wireseal.dev/v1/models`](https://api.wireseal.dev/v1/models):

```bash
# Change directory into your codebase
cd /to/your/project

# Automatic cross-provider failover on 402/429 exhaustion
aider --model openai/wireseal/never-stop

# Fail-closed Zero-Data-Retention routing with in-RAM secret scrubbing
aider --model openai/wireseal/auto:zdr:redact

# Or a specific canonical model ID from /v1/models
aider --model openai/deepseek/deepseek-v4.1-flash-1214
```

## Optional provider routing

You can pass Wireseal provider preferences in `.aider.model.settings.yml`:

```yaml
- name: openai/deepseek/deepseek-v4.1-flash-1214
  extra_params:
    extra_body:
      provider:
        order: ["groq", "google-ai-studio", "openrouter"]
        allow_fallbacks: true
```

See the [Wireseal developer documentation](https://wireseal.dev/developers) and
Aider's [model warnings](warnings.html) for details on custom OpenAI-compatible models.
