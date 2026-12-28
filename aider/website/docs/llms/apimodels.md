---
parent: Connecting to LLMs
nav_order: 500
---

# APIMODELS

Aider can connect to LLMs served through [APIMODELS](https://apimodels.app), a unified OpenAI-compatible API gateway (`https://api.apimodels.app/v1`) supporting frontier LLMs (`gpt-6-luna`, `claude-opus-5-5`) as well as video (`seedance-2.0-mini` at `$0.0225/s`, `seedance-2.0-fast`, `kling-4.5` at `$0.04165/s` draft) and image (`nano-banana-3` at `$0.02/1K`) models under one API key.

First, install aider:

{% include install.md %}

Then configure your APIMODELS endpoint and API key (from your [APIMODELS dashboard](https://apimodels.app)):

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://api.apimodels.app/v1
export OPENAI_API_KEY=<your-apimodels-api-key>

# Windows:
setx OPENAI_API_BASE https://api.apimodels.app/v1
setx OPENAI_API_KEY <your-apimodels-api-key>
# ... restart shell after setx commands
```

Start working with aider and APIMODELS on your codebase by prefixing the model name with `openai/`:

```bash
# Change directory into your codebase
cd /to/your/project

# Use Claude Opus 5.5 via APIMODELS
aider --model openai/claude-opus-5-5

# Or use GPT-6 Luna via APIMODELS
aider --model openai/gpt-6-luna
```

See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.
