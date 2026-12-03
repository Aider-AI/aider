---
parent: Connecting to LLMs
nav_order: 500
---

# OceanToken

[OceanToken](https://oceantoken.ai) serves models from the leading labs through one
OpenAI-compatible API key. Aider connects to it as an OpenAI-compatible endpoint:

```
python -m pip install -U aider-chat

export OPENAI_API_BASE=https://api.oceantoken.ai/v1
export OPENAI_API_KEY=<your OceanToken key>   # Mac/Linux
setx   OPENAI_API_BASE https://api.oceantoken.ai/v1   # Windows, restart shell after setx
setx   OPENAI_API_KEY  <your OceanToken key>

# Prefix the model id with openai/ so aider uses the OpenAI-compatible client
aider --model openai/deepseek/deepseek-v4-pro
aider --model openai/anthropic/claude-sonnet-5.5
```

Model ids are listed at [oceantoken.ai/models](https://oceantoken.ai/models).
Aider has no built-in context window or price data for these ids; add them to
`.aider.model.metadata.json` if you want aider to show costs and token limits
(see [model warnings](/docs/llms/warnings.html)).
