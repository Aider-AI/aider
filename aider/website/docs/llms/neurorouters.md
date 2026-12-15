---
parent: Connecting to LLMs
nav_order: 510
---

# NeuroRouters

Aider can connect to 550+ frontier and open-weight models through [NeuroRouters](https://neurorouters.com/models) using its OpenAI-compatible API endpoint (`https://neurorouters.com/api/v1`).
You will need a [NeuroRouters API key](https://neurorouters.com/billing?activeTab=api_keys).

First, install aider:

{% include install.md %}

Then configure your NeuroRouters endpoint and API key:

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://neurorouters.com/api/v1
export OPENAI_API_KEY=<your-neurorouters-key>

# Windows (restart shell after setx commands):
setx OPENAI_API_BASE https://neurorouters.com/api/v1
setx OPENAI_API_KEY <your-neurorouters-key>
```

Start working with aider and NeuroRouters on your codebase by prefixing any model ID from the [NeuroRouters model catalog](https://neurorouters.com/models) with `openai/`:

```bash
# Change directory into your codebase
cd /to/your/project

# Example with Claude Sonnet or Qwen
aider --model openai/anthropic/claude-sonnet-4
```

See the [model warnings](warnings.html) section for information on warnings which may occur when using custom OpenAI-compatible model IDs.
