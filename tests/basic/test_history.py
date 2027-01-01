import re
from unittest import TestCase, mock

from aider.history import ChatSummary
from aider.models import Model


def count(msg):
    if isinstance(msg, list):
        return sum(count(m) for m in msg)
    return len(msg["content"].split())


class TestChatSummary(TestCase):
    def setUp(self):
        self.mock_model = mock.Mock(spec=Model)
        self.mock_model.name = "gpt-3.5-turbo"
        self.mock_model.token_count = count
        self.mock_model.info = {"max_input_tokens": 4096}
        self.mock_model.simple_send_with_retries = mock.Mock()
        self.chat_summary = ChatSummary(self.mock_model, max_tokens=100)

    def test_initialization(self):
        self.assertIsInstance(self.chat_summary, ChatSummary)
        self.assertEqual(self.chat_summary.max_tokens, 100)

    def test_too_big(self):
        messages = [
            {"role": "user", "content": "This is a short message"},
            {"role": "assistant", "content": "This is also a short message"},
        ]
        self.assertFalse(self.chat_summary.too_big(messages))

        long_message = {"role": "user", "content": " ".join(["word"] * 101)}
        self.assertTrue(self.chat_summary.too_big([long_message]))

    def test_tokenize(self):
        messages = [
            {"role": "user", "content": "Hello world"},
            {"role": "assistant", "content": "Hi there"},
        ]
        tokenized = self.chat_summary.tokenize(messages)
        self.assertEqual(tokenized, [(2, messages[0]), (2, messages[1])])

    def test_summarize_all(self):
        self.mock_model.simple_send_with_retries.return_value = "This is a summary"
        messages = [
            {"role": "user", "content": "Hello world"},
            {"role": "assistant", "content": "Hi there"},
        ]
        summary = self.chat_summary.summarize_all(messages)
        self.assertEqual(
            summary,
            [
                {
                    "role": "user",
                    "content": (
                        "I spoke to you previously about a number of things.\nThis is a summary"
                    ),
                }
            ],
        )

    def test_summarize(self):
        N = 100
        messages = [None] * (2 * N)
        for i in range(N):
            messages[2 * i] = {"role": "user", "content": f"Message {i}"}
            messages[2 * i + 1] = {"role": "assistant", "content": f"Response {i}"}

        with mock.patch.object(
            self.chat_summary,
            "summarize_all",
            return_value=[{"role": "user", "content": "Summary"}],
        ):
            result = self.chat_summary.summarize(messages)

        print(result)
        self.assertIsInstance(result, list)
        self.assertGreater(len(result), 0)
        self.assertLess(len(result), len(messages))
        self.assertEqual(result[0]["content"], "Summary")

    def make_marker_summarizer(self, max_input_tokens=612):
        # Budget inside summarize_all is max_input_tokens - 512 = 100 tokens.
        sent = []

        def fake_send(messages):
            content = messages[-1]["content"]
            sent.append(content)
            markers = sorted(set(re.findall(r"MARK\d+", content)), key=lambda m: int(m[4:]))
            return "summary " + " ".join(markers)

        model = mock.Mock(spec=Model)
        model.name = "fake"
        model.token_count = count
        model.info = {"max_input_tokens": max_input_tokens}
        model.simple_send_with_retries = mock.Mock(side_effect=fake_send)
        return ChatSummary(model, max_tokens=100), sent

    def test_summarize_does_not_drop_middle_of_long_head(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = []
        for i in range(40):
            messages.append({"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 9)})
            messages.append(
                {"role": "assistant", "content": f"MARK{i} " + " ".join(["filler"] * 9)}
            )
        messages.append({"role": "user", "content": "tail question"})
        messages.append({"role": "assistant", "content": "tail answer"})

        result = chat_summary.summarize(messages)

        seen = set()
        for payload in sent:
            seen.update(re.findall(r"MARK\d+", payload))
        in_result = set()
        for msg in result:
            in_result.update(re.findall(r"MARK\d+", msg["content"]))
        dropped = [f"MARK{i}" for i in range(40) if f"MARK{i}" not in seen | in_result]
        self.assertEqual(dropped, [])
        # The recent tail is still preserved verbatim.
        self.assertEqual(result[-2:], messages[-2:])

    def test_summarize_all_chunks_oversized_input_in_order(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)} for i in range(10)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertGreater(len(sent), 1)
        # Every chunk payload fits the 100-token budget, and the final
        # merge payload carries the chunk summaries in original order.
        for payload in sent[:-1]:
            self.assertLessEqual(len(payload.split()), 130)
        merged = re.findall(r"MARK\d+", sent[-1])
        self.assertEqual(merged, [f"MARK{i}" for i in range(10)])
        self.assertIn("MARK0", summary[0]["content"])
        self.assertIn("MARK9", summary[0]["content"])

    def test_summarize_all_single_oversized_message_still_sent(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [{"role": "user", "content": "MARK0 " + " ".join(["filler"] * 500)}]

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(len(sent), 1)
        self.assertIn("MARK0", sent[0])
        self.assertIn("MARK0", summary[0]["content"])

    def test_fallback_to_second_model(self):
        mock_model1 = mock.Mock(spec=Model)
        mock_model1.name = "gpt-4"
        mock_model1.simple_send_with_retries = mock.Mock(side_effect=Exception("Model 1 failed"))
        mock_model1.info = {"max_input_tokens": 4096}
        mock_model1.token_count = lambda msg: len(msg["content"].split())

        mock_model2 = mock.Mock(spec=Model)
        mock_model2.name = "gpt-3.5-turbo"
        mock_model2.simple_send_with_retries = mock.Mock(return_value="Summary from Model 2")
        mock_model2.info = {"max_input_tokens": 4096}
        mock_model2.token_count = lambda msg: len(msg["content"].split())

        chat_summary = ChatSummary([mock_model1, mock_model2], max_tokens=100)

        messages = [
            {"role": "user", "content": "Hello world"},
            {"role": "assistant", "content": "Hi there"},
        ]

        summary = chat_summary.summarize_all(messages)

        # Check that both models were tried
        mock_model1.simple_send_with_retries.assert_called_once()
        mock_model2.simple_send_with_retries.assert_called_once()

        # Check that we got a summary from the second model
        self.assertEqual(
            summary,
            [
                {
                    "role": "user",
                    "content": (
                        "I spoke to you previously about a number of things.\nSummary from Model 2"
                    ),
                }
            ],
        )
