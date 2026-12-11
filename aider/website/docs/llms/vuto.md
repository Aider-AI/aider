---
parent: Connecting to LLMs
nav_order: 550
---

# Vuto 2

Aider can connect to [Vuto 2](https://vuto.ai/developers) (`vuto-2`, 524,288 context window, 16,384 max output tokens) through its OpenAI-compatible API endpoint at `https://vuto.ai/v2`.
Create an API key in the [Vuto Console](https://vuto.ai/console/keys).

First, install aider:

{% include install.md %}

Then configure your API endpoint and key:

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://vuto.ai/v2
export OPENAI_API_KEY=<your-vuto-api-key>

# Windows:
setx OPENAI_API_BASE https://vuto.ai/v2
setx OPENAI_API_KEY <your-vuto-api-key>
# ... restart shell after setx commands
```

Start working with aider and `vuto-2` on your codebase:

```bash
# Change directory into your codebase
cd /to/your/project

aider --model openai/vuto-2
```

For full API specifications and model options, see [vuto.ai/developers](https://vuto.ai/developers) and [vuto.ai/pricing](https://vuto.ai/pricing).
