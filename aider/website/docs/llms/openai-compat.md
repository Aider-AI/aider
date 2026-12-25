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

See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.

## Example with AEON AI Gateway

For a gateway that serves Claude through an OpenAI-compatible API,
use the `openai/` prefix even though the model is from Anthropic.
With your AEON key in `AEON_API_KEY`, run this in a POSIX shell:

```bash
OPENAI_API_BASE=https://ai-gateway.aeon.xyz/v1 \
OPENAI_API_KEY="$AEON_API_KEY" \
aider --model openai/claude-haiku-5-5
```

The two environment settings apply only to this command.
Aider uses the prefix to select the adapter and sends
`claude-haiku-5-5` to the gateway.
