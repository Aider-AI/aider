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

## Separate endpoints for architect and editor models

You can connect the architect and editor to different OpenAI-compatible
servers without a routing proxy. Set `extra_params.api_base` for each model
in a `.aider.model.settings.yml` file in your project:

```yaml
- name: openai/local-architect
  extra_params:
    api_base: http://127.0.0.1:8000/v1
    api_key: unused
- name: openai/local-editor
  extra_params:
    api_base: http://127.0.0.1:8001/v1
    api_key: unused
```

Replace `local-architect` and `local-editor` with the model names served by
your endpoints. Keep the `openai/` prefix in Aider's configuration and
command-line arguments; the API requests use the names without that prefix.
Include `/v1` in each URL if your server requires it.

Start Aider in architect mode:

```bash
aider --architect --model openai/local-architect --editor-model openai/local-editor --weak-model openai/local-editor --api-key openai=unused
```

The architect sends its requests to port 8000. The editor sends its requests
to port 8001. The explicit `--weak-model` also sends background tasks, such
as summarization and commit messages, to the editor endpoint.

The `unused` key is a placeholder for local servers that do not require
authentication. Setting it explicitly also avoids using a shared API key
for those local requests. For authenticated endpoints, set each model's
`extra_params.api_key` to the key required by that server; don't commit
credentials to your repository. Per-model `api_base` and `api_key` values
override the shared OpenAI endpoint and key for that model's requests.

If both servers expose the same model name, use distinct names in Aider's
settings and set `extra_params.model` to `openai/<served-model-name>` for
each entry. This keeps the two endpoint configurations separate.

These settings select models by their Aider roles, not by task difficulty.
They do not automatically fall back to another endpoint on failure.
Avoid setting `api_base`, `api_key`, or `model` under the special
`aider/extra_params` entry when you need different values per model:
those shared settings take precedence over model-specific settings.

See [advanced model settings](../config/adv-model-settings.html) for
configuration file locations and other per-model options.

See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.
