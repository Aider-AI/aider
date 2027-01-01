import argparse

from aider import models, prompts
from aider.dump import dump  # noqa: F401


class ChatSummary:
    def __init__(self, models=None, max_tokens=1024):
        if not models:
            raise ValueError("At least one model must be provided")
        self.models = models if isinstance(models, list) else [models]
        self.max_tokens = max_tokens
        self.token_count = self.models[0].token_count

    def too_big(self, messages):
        sized = self.tokenize(messages)
        total = sum(tokens for tokens, _msg in sized)
        return total > self.max_tokens

    def tokenize(self, messages):
        sized = []
        for msg in messages:
            tokens = self.token_count(msg)
            sized.append((tokens, msg))
        return sized

    def summarize(self, messages, depth=0):
        messages = self.summarize_real(messages)
        if messages and messages[-1]["role"] != "assistant":
            messages.append(dict(role="assistant", content="Ok."))
        return messages

    def summarize_real(self, messages, depth=0):
        if not self.models:
            raise ValueError("No models available for summarization")

        sized = self.tokenize(messages)
        total = sum(tokens for tokens, _msg in sized)
        if total <= self.max_tokens and depth == 0:
            return messages

        min_split = 4
        if len(messages) <= min_split or depth > 3:
            return self.summarize_all(messages)

        tail_tokens = 0
        split_index = len(messages)
        half_max_tokens = self.max_tokens // 2

        # Iterate over the messages in reverse order
        for i in range(len(sized) - 1, -1, -1):
            tokens, _msg = sized[i]
            if tail_tokens + tokens < half_max_tokens:
                tail_tokens += tokens
                split_index = i
            else:
                break

        # Ensure the head ends with an assistant message
        while messages[split_index - 1]["role"] != "assistant" and split_index > 1:
            split_index -= 1

        if split_index <= min_split:
            return self.summarize_all(messages)

        # Split head and tail
        tail = messages[split_index:]

        # Summarize the whole head. summarize_all chunks it to fit the
        # summarizer model's input limit instead of dropping the messages
        # that do not fit in a single call.
        summary = self.summarize_all(messages[:split_index])

        # If the combined summary and tail still fits, return directly
        summary_tokens = self.token_count(summary)
        tail_tokens = sum(tokens for tokens, _ in sized[split_index:])
        if summary_tokens + tail_tokens < self.max_tokens:
            return summary + tail

        # Otherwise recurse with increased depth
        return self.summarize_real(summary + tail, depth + 1)

    def summarize_all(self, messages, _depth=0):
        if not messages:
            return []

        # Precompute token limit (fallback to 4096 if undefined)
        model_max_input_tokens = (self.models[0].info or {}).get("max_input_tokens") or 4096
        # Reserve a buffer for the prompt and safety margin. Keep the
        # budget positive so chunking always makes progress, even for a
        # model whose context is smaller than the reserve.
        budget = max(model_max_input_tokens - 512, 1)

        sized = self.tokenize(messages)
        total = sum(tokens for tokens, _msg in sized)
        if total > budget and len(messages) > 1 and _depth < 3:
            # The messages do not fit in one summarizer call. Split them
            # into consecutive chunks that do, summarize each chunk, then
            # merge the chunk summaries. Every message is summarized;
            # none is silently dropped.
            chunks = []
            chunk = []
            chunk_tokens = 0
            for tokens, msg in sized:
                if chunk and chunk_tokens + tokens > budget:
                    chunks.append(chunk)
                    chunk = []
                    chunk_tokens = 0
                chunk.append(msg)
                chunk_tokens += tokens
            if chunk:
                chunks.append(chunk)

            if len(chunks) > 1:
                summaries = []
                for chunk in chunks:
                    summaries.extend(self.summarize_all(chunk, _depth + 1))
                return self.summarize_all(summaries, _depth + 1)

        content = ""
        for msg in messages:
            role = msg["role"].upper()
            if role not in ("USER", "ASSISTANT"):
                continue
            content += f"# {role}\n"
            content += msg["content"]
            if not content.endswith("\n"):
                content += "\n"

        summarize_messages = [
            dict(role="system", content=prompts.summarize),
            dict(role="user", content=content),
        ]

        for model in self.models:
            try:
                summary = model.simple_send_with_retries(summarize_messages)
                if summary is not None:
                    summary = prompts.summary_prefix + summary
                    return [dict(role="user", content=summary)]
            except Exception as e:
                print(f"Summarization failed for model {model.name}: {str(e)}")

        raise ValueError("summarizer unexpectedly failed for all models")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("filename", help="Markdown file to parse")
    args = parser.parse_args()

    model_names = ["gpt-3.5-turbo", "gpt-4"]  # Add more model names as needed
    model_list = [models.Model(name) for name in model_names]
    summarizer = ChatSummary(model_list)

    with open(args.filename, "r") as f:
        text = f.read()

    summary = summarizer.summarize_chat_history_markdown(text)
    dump(summary)


if __name__ == "__main__":
    main()
