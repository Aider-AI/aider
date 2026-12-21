---
parent: Connecting to LLMs
nav_order: 500
---

# YQI AI

Aider can connect to [YQI AI](https://api.yqiai.ai), an OpenAI-compatible
gateway with one key for 64 models (Claude, GPT, Gemini, DeepSeek, Grok,
Qwen and more). Pricing is a multiplier on official list prices starting
at ×0.67, with a ¥10 minimum top-up and unused-balance refunds.
The service is for users outside mainland China.

First, install aider:

{% include install.md %}

Then configure your API key and endpoint:

```
# Mac/Linux:
export OPENAI_API_BASE=https://api.yqiai.ai/v1
export OPENAI_API_KEY=<your YQI AI key>

# Windows:
setx OPENAI_API_BASE https://api.yqiai.ai/v1
setx OPENAI_API_KEY <your YQI AI key>
# ... restart shell after setx commands
```

Start working with aider and YQI AI on your codebase:

```bash
# Change directory into your codebase
cd /to/your/project

# Prefix the model name with openai/
aider --model openai/claude-sonnet-5-5
```

See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.
