---
parent: Connecting to LLMs
nav_order: 500
---

# Morse

Aider can connect to [Morse](https://trymorse.ai/inference), a private, OpenAI compatible API
whose catalog includes uncensored and abliterated open-weight models (DeepSeek V4.1 Flash,
GLM 5.3, Qwen3.8 27B and Kimi K3.1 Pro uncensored variants) alongside standard ones
(Qwen, DeepSeek, Kimi, GLM and others), with zero data retention on every model.
It uses aider's [OpenAI compatible](openai-compat.html) support, so there's nothing extra to install.
Get an API key from the [Morse console](https://trymorse.ai/inference).

First, install aider:

{% include install.md %}

Then configure your API key and the Morse endpoint:

```
# Mac/Linux:
export OPENAI_API_BASE=https://inference.trymorse.ai/v1
export OPENAI_API_KEY=<key>

# Windows:
setx OPENAI_API_BASE https://inference.trymorse.ai/v1
setx OPENAI_API_KEY <key>
# ... restart shell after setx commands
```

Start working with aider and Morse on your codebase:

```bash
# Change directory into your codebase
cd /to/your/project

# Morse model ids contain a slash; keep it after the openai/ prefix
aider --model openai/qwen/qwen3-coder --weak-model openai/z-ai/glm-5.3-flash
```

Other models that work well for editing include `openai/moonshotai/kimi-k3.1-pro`
and `openai/deepseek/deepseek-v4.1-flash`.
The full list of model ids, with context sizes and prices, is public:

```bash
curl https://inference.trymorse.ai/v1/models
```

## Model settings and metadata

Aider doesn't know these models yet, so it warns about the context window
and picks a default edit format.
You can describe a model in `.aider.model.settings.yml`, in your home directory or
the root of your git repo:

```yaml
- name: openai/qwen/qwen3-coder
  edit_format: diff
  use_repo_map: true
```

To clear the unknown context window and cost warning, add an entry to
`.aider.model.metadata.json` (limits and prices from the models endpoint above):

```json
{
    "openai/qwen/qwen3-coder": {
        "max_input_tokens": 262144,
        "max_output_tokens": 65536,
        "input_cost_per_token": 0.000000375,
        "output_cost_per_token": 0.00000125,
        "litellm_provider": "openai",
        "mode": "chat"
    }
}
```

See [advanced model settings](/docs/config/adv-model-settings.html) and the
[model warnings](warnings.html) section for more.
