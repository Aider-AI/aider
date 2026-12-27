---
parent: Connecting to LLMs
nav_order: 500
---

# OpenAI compatible APIs

Aider can connect to any LLM which is accessible via an OpenAI compatible API endpoint.

First, install aider:

{% include install.md %}

Then configure your API key and endpoint:

```
# Mac/Linux:
export OPENAI_API_BASE=<endpoint>
export OPENAI_API_KEY=<key>

# Windows:
setx OPENAI_API_BASE <endpoint>
setx OPENAI_API_KEY <key>
# ... restart shell after setx commands
```

Start working with aider and your OpenAI compatible API on your codebase:

```bash
# Change directory into your codebase
cd /to/your/project

# Prefix the model name with openai/
aider --model openai/<model-name>
```

### Use a different provider for one session

On macOS or Linux, you can set both variables for a single command.
This leaves the API key and endpoint used by other tools in your shell unchanged.
For example, if you already have `GREENPT_API_KEY` set, run:

```bash
OPENAI_API_BASE=https://api.greenpt.ai/v1 \
OPENAI_API_KEY="${GREENPT_API_KEY:?Set GREENPT_API_KEY first}" \
aider --model openai/deepseek-v4.1-flash-1214
```

For GLM with API credits, change the last argument to `openai/glm-5.4`.
Keep the `openai/` prefix even when the host is another provider.
Use the API root as the base URL, without `/chat/completions`.

See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.
