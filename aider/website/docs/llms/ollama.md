---
parent: Connecting to LLMs
nav_order: 500
---

# Ollama

Aider can connect to local Ollama models.

First, install aider:

{% include install.md %}

Then configure your Ollama API endpoint (usually the default):

```bash
export OLLAMA_API_BASE=http://127.0.0.1:11434 # Mac/Linux
setx   OLLAMA_API_BASE http://127.0.0.1:11434 # Windows, restart shell after setx
```

Start working with aider and Ollama on your codebase:

```
# Pull the model
ollama pull <model>

# Start your ollama server, increasing the context window to 8k tokens
OLLAMA_CONTEXT_LENGTH=8192 ollama serve

# In another terminal window, change directory into your codebase
cd /to/your/project

aider --model ollama_chat/<model>
```

{: .note }
Using `ollama_chat/` is recommended over `ollama/`.

## Measuring response timing

Add `--show-model-timing` to see the selected model's client-observed duration
for each chat request, including failed, cancelled and length-limited attempts:

```
aider --model ollama_chat/<model> --show-model-timing
```

For streaming responses, aider also shows time to the first **content chunk**
and the number of content chunks observed. Role-only, empty and usage-only
chunks do not count; reasoning and function-call chunks do count.
Chunks can contain multiple tokens: these are **not token timings** or tokens
per second. If no content arrives, first-content latency is unavailable, not zero.
With `--no-stream`, only total request duration is shown.
Streams that finish without content are labelled `empty`, not `completed`.

These measurements use a monotonic client clock and include waiting, network
transport and response processing, not just model inference. Each retry is a
separate attempt; background cache warming, summaries and commit messages are
not included. Timing is off by default (`--no-show-model-timing`) and adds only
a terminal report, no new log file or telemetry event. It does not record
prompts, responses or credentials, and makes no additional model requests.
Existing chat history and analytics settings are unchanged.
Timing is independent of aider's token counts and API cost estimates; it does
not measure electricity use or cost.


See the [model warnings](warnings.html)
section for information on warnings which will occur
when working with models that aider is not familiar with.

## API Key

If you are using an ollama that requires an API key you can set `OLLAMA_API_KEY`:

```
export OLLAMA_API_KEY=<api-key> # Mac/Linux
setx   OLLAMA_API_KEY <api-key> # Windows, restart shell after setx
```

## Setting the context window size

[Ollama uses a 2k context window by default](https://github.com/ollama/ollama/blob/main/docs/faq.md#how-can-i-specify-the-context-window-size),
which is very small for working with aider.
It also **silently** discards context that exceeds the window. 
This is especially dangerous because many users don't even realize that most of their data
is being discarded by Ollama.
 
By default, aider sets Ollama's context window 
to be large enough for each request you send plus 8k tokens for the reply.
This ensures data isn't silently discarded by Ollama.

If you'd like you can configure a fixed sized context window instead
with an
[`.aider.model.settings.yml` file](https://aider.chat/docs/config/adv-model-settings.html#model-settings)
like this:

```
- name: ollama/qwen2.5-coder:32b-instruct-fp16
  extra_params:
    num_ctx: 65536
```

