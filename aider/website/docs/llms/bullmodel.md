---
parent: Connecting to LLMs
nav_order: 520
---

# BullModel

Aider can connect to 220+ frontier and open-weight models through [BullModel](https://www.bullmodel.com/models/directory/) using its OpenAI-compatible API endpoint (`https://api.bullmodel.com/v1`) or Anthropic-compatible endpoint (`https://api.bullmodel.com`).
You will need a [BullModel API key](https://www.bullmodel.com/console/sign-in).

First, install aider:

{% include install.md %}

Then configure your BullModel endpoint and API key:

```bash
# Mac/Linux:
export OPENAI_API_BASE=https://api.bullmodel.com/v1
export OPENAI_API_KEY=<your-bullmodel-key>

# Windows (restart shell after setx commands):
setx OPENAI_API_BASE https://api.bullmodel.com/v1
setx OPENAI_API_KEY <your-bullmodel-key>
```

Start working with aider and BullModel on your codebase by prefixing any model ID from the [BullModel model directory](https://www.bullmodel.com/models/directory/) with `openai/`:

```bash
# Change directory into your codebase
cd /to/your/project

# Examples with Claude, GPT, or DeepSeek
aider --model openai/claude-sonnet-4.6
aider --model openai/gpt-5.4
aider --model openai/deepseek-v4.1-flash
```

See the [model warnings](warnings.html) section for information on warnings which may occur when working with models through OpenAI-compatible endpoints.
