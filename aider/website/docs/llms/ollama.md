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

Automatic context sizes are rounded up to 2048-token blocks. Small prompt
changes within a block keep the same context size, avoiding Ollama runner
reloads and allowing reuse of its prompt KV cache. This can allocate up to
2047 additional context tokens, so allow for the extra memory. Crossing a block
boundary still changes the context size and may reload the runner.
An explicitly configured `num_ctx` is passed through unchanged.

`num_ctx` reserves context/KV capacity; it is not the number of input or
cache-read tokens consumed or billed. Rounding across a block boundary does
not add the reserved capacity to token usage or cost reports. Aider uses
reported prompt, output, and cache usage when available, or estimates message
and output tokens when usage is absent, independently of this allocation.
Local Ollama KV reuse does not itself imply a billable cache-read count or
monetary savings.

If you'd like you can configure a fixed sized context window instead
with an
[`.aider.model.settings.yml` file](https://aider.chat/docs/config/adv-model-settings.html#model-settings)
like this:

```
- name: ollama/qwen2.5-coder:32b-instruct-fp16
  extra_params:
    num_ctx: 65536
```

## Prompt cache reuse

Keeping the context size unchanged removes one cause of runner reloads; it does
not guarantee a cache hit. Ollama also needs a matching token prefix and a
resident model runner. Changed repository content, conversation summarization,
or model eviction can invalidate some or all of that prefix. Only unchanged
prefix tokens can be reused, including earlier assistant messages. This is KV
reuse, not a response cache that returns an old answer instead of generating
a new one.

The expected benefit is reduced model-loading and prompt-processing time on
subsequent coding or repair requests, not faster token decoding or better code.
Measure full generation and repair requests, and execute checks on the final
code. Report failures separately rather than counting faster incorrect answers
as a coding speedup. A one-token repeated-prefix benchmark measures cache
overhead, not end-to-end coding performance.

For an end-to-end comparison, use the same tasks, model, and runtime settings
for both conditions, alternate their order, and start each sequence with a
fresh dedicated runner. Record context allocation separately from reported
token usage, and report memory use, generation/review/repair latency, and final
test pass rates. Include failed tasks; if no tasks pass, successful-coding
throughput gains are undefined. See the
[benchmark harness](https://github.com/Aider-AI/aider/tree/main/benchmark)
for running coding evaluations inside Docker rather than executing generated
code directly on the host.

This context-sizing behavior applies to both CPU and GPU Ollama runners.
Actual gains and memory costs depend on the model, hardware, prompt changes,
and runtime settings; CPU measurements do not establish GPU or cloud parity.

