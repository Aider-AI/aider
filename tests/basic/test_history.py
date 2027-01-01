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

    def make_marker_summarizer(self, max_input_tokens=612, info="default", responder=None):
        # Budget inside summarize_all is max_input_tokens - 512 = 100 tokens.
        sent = []

        def fake_send(messages):
            content = messages[-1]["content"]
            sent.append(content)
            if responder is not None:
                return responder(content)
            markers = sorted(set(re.findall(r"MARK\d+", content)), key=lambda m: int(m[4:]))
            return "summary " + " ".join(markers)

        model = mock.Mock(spec=Model)
        model.name = "fake"
        model.token_count = count
        model.info = {"max_input_tokens": max_input_tokens} if info == "default" else info
        model.simple_send_with_retries = mock.Mock(side_effect=fake_send)
        return ChatSummary(model, max_tokens=100), sent

    @staticmethod
    def markers_in(texts):
        found = set()
        for text in texts:
            found.update(re.findall(r"MARK\d+", text))
        return found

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

    def test_summarize_empty_history_makes_no_model_call(self):
        chat_summary, sent = self.make_marker_summarizer()

        self.assertEqual(chat_summary.summarize([]), [])
        self.assertEqual(chat_summary.summarize_all([]), [])
        self.assertEqual(sent, [])

    def test_summarize_all_single_small_message_single_call(self):
        chat_summary, sent = self.make_marker_summarizer()

        summary = chat_summary.summarize_all([{"role": "user", "content": "MARK0 hello"}])

        self.assertEqual(len(sent), 1)
        self.assertIn("MARK0", summary[0]["content"])

    def test_summarize_all_exactly_at_budget_single_call(self):
        chat_summary, sent = self.make_marker_summarizer()
        # 50 + 50 tokens == the 100-token budget: no chunking.
        messages = [
            {"role": "user", "content": "MARK0 " + " ".join(["filler"] * 49)},
            {"role": "assistant", "content": "MARK1 " + " ".join(["filler"] * 49)},
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(len(sent), 1)
        self.assertEqual(self.markers_in([summary[0]["content"]]), {"MARK0", "MARK1"})

    def test_summarize_all_one_token_over_budget_chunks(self):
        chat_summary, sent = self.make_marker_summarizer()
        # 50 + 51 tokens == budget + 1: two chunks, then one merge call.
        messages = [
            {"role": "user", "content": "MARK0 " + " ".join(["filler"] * 49)},
            {"role": "assistant", "content": "MARK1 " + " ".join(["filler"] * 50)},
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(len(sent), 3)
        self.assertEqual(re.findall(r"MARK\d+", sent[0]), ["MARK0"])
        self.assertEqual(re.findall(r"MARK\d+", sent[1]), ["MARK1"])
        self.assertEqual(re.findall(r"MARK\d+", sent[2]), ["MARK0", "MARK1"])
        self.assertEqual(self.markers_in([summary[0]["content"]]), {"MARK0", "MARK1"})

    def test_summarize_all_exact_chunk_fill_makes_no_empty_chunk(self):
        chat_summary, sent = self.make_marker_summarizer()
        # Four 50-token messages fill two 100-token chunks exactly.
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 49)} for i in range(4)
        ]

        chat_summary.summarize_all(messages)

        self.assertEqual(len(sent), 3)
        self.assertEqual(re.findall(r"MARK\d+", sent[0]), ["MARK0", "MARK1"])
        self.assertEqual(re.findall(r"MARK\d+", sent[1]), ["MARK2", "MARK3"])

    def test_summarize_all_oversized_message_between_small_ones(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [
            {"role": "user", "content": "MARK0 " + " ".join(["filler"] * 9)},
            {"role": "user", "content": "MARK1 " + " ".join(["filler"] * 500)},
            {"role": "user", "content": "MARK2 " + " ".join(["filler"] * 9)},
        ]

        summary = chat_summary.summarize_all(messages)

        # The oversized message is sent alone; order is preserved.
        self.assertEqual(
            [re.findall(r"MARK\d+", payload) for payload in sent],
            [["MARK0"], ["MARK1"], ["MARK2"], ["MARK0", "MARK1", "MARK2"]],
        )
        self.assertEqual(self.markers_in([summary[0]["content"]]), {"MARK0", "MARK1", "MARK2"})

    def test_summarize_all_huge_history_preserves_every_message(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)} for i in range(60)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertGreater(len(sent), 1)
        for payload in sent:
            self.assertLessEqual(len(payload.split()), 130)
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(60)},
        )

    def test_summarize_all_tiny_context_budget_clamp_terminates(self):
        # max_input_tokens below the 512 reserve: budget clamps to 1, so
        # every message is its own chunk and merging still terminates.
        chat_summary, sent = self.make_marker_summarizer(max_input_tokens=100)
        messages = [{"role": "user", "content": f"MARK{i} filler filler"} for i in range(5)]

        summary = chat_summary.summarize_all(messages)

        self.assertGreater(len(sent), 1)
        self.assertLessEqual(len(sent), 20)
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(5)},
        )

    def test_summarize_all_missing_model_info_uses_fallback_budget(self):
        # info=None falls back to a 4096-token context (3584 budget):
        # 4 x 1000 tokens chunk as 3 + 1, then merge.
        chat_summary, sent = self.make_marker_summarizer(info=None)
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 999)} for i in range(4)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(len(sent), 3)
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(4)},
        )

    def test_summarize_all_degenerate_model_info_does_not_crash(self):
        for info in ({}, {"max_input_tokens": None}, {"max_input_tokens": 0}):
            with self.subTest(info=info):
                chat_summary, sent = self.make_marker_summarizer(info=info)

                summary = chat_summary.summarize_all([{"role": "user", "content": "MARK0 hello"}])

                self.assertEqual(len(sent), 1)
                self.assertIn("MARK0", summary[0]["content"])

    def test_summarize_all_zero_token_and_system_messages(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [{"role": "system", "content": "system prompt"}]
        for i in range(6):
            messages.append({"role": "user", "content": ""})
            messages.append({"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)})

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(self.markers_in(sent), {f"MARK{i}" for i in range(6)})
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(6)},
        )

    def test_summarize_all_non_shrinking_model_terminates(self):
        # A model that echoes its input never shrinks the text; the depth
        # cap must still terminate with every message represented.
        chat_summary, sent = self.make_marker_summarizer(responder=lambda content: content)
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)} for i in range(10)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertLessEqual(len(sent), 20)
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(10)},
        )

    def test_summarize_large_summaries_recursion_terminates(self):
        def big_summary(content):
            markers = sorted(set(re.findall(r"MARK\d+", content)), key=lambda m: int(m[4:]))
            return "summary " + " ".join(markers) + " " + " ".join(["filler"] * 200)

        chat_summary, sent = self.make_marker_summarizer(responder=big_summary)
        messages = []
        for i in range(20):
            messages.append({"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 9)})
            messages.append(
                {"role": "assistant", "content": f"MARK{i} " + " ".join(["filler"] * 9)}
            )

        result = chat_summary.summarize(messages)

        self.assertLessEqual(len(sent), 30)
        self.assertGreater(len(result), 0)
        self.assertEqual(self.markers_in(sent), {f"MARK{i}" for i in range(20)})

    def test_summarize_all_chunked_fallback_to_second_model(self):
        sent = []

        def fake_send(messages):
            content = messages[-1]["content"]
            sent.append(content)
            markers = sorted(set(re.findall(r"MARK\d+", content)), key=lambda m: int(m[4:]))
            return "summary " + " ".join(markers)

        failing = mock.Mock(spec=Model)
        failing.name = "failing"
        failing.token_count = count
        failing.info = {"max_input_tokens": 612}
        failing.simple_send_with_retries = mock.Mock(side_effect=Exception("down"))

        working = mock.Mock(spec=Model)
        working.name = "working"
        working.token_count = count
        working.info = {"max_input_tokens": 612}
        working.simple_send_with_retries = mock.Mock(side_effect=fake_send)

        chat_summary = ChatSummary([failing, working], max_tokens=100)
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)} for i in range(10)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertGreater(len(sent), 1)
        self.assertEqual(failing.simple_send_with_retries.call_count, len(sent))
        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(10)},
        )

    def test_summarize_all_all_models_return_none_raises(self):
        chat_summary, sent = self.make_marker_summarizer(responder=lambda content: None)
        messages = [
            {"role": "user", "content": f"MARK{i} " + " ".join(["filler"] * 29)} for i in range(10)
        ]

        with self.assertRaises(ValueError):
            chat_summary.summarize_all(messages)
        self.assertGreater(len(sent), 0)

    def test_summarize_all_multiline_unicode_content(self):
        chat_summary, sent = self.make_marker_summarizer()
        messages = [
            {
                "role": "user",
                "content": f"MARK{i} café ☕\nsecond line " + " ".join(["filler"] * 27),
            }
            for i in range(6)
        ]

        summary = chat_summary.summarize_all(messages)

        self.assertEqual(
            self.markers_in([summary[0]["content"]]),
            {f"MARK{i}" for i in range(6)},
        )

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
