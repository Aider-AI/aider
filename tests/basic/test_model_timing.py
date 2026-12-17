import unittest
from unittest.mock import patch

from aider.model_timing import ModelTiming


class TestModelTiming(unittest.TestCase):
    def test_first_content_is_measured_once_not_per_token(self):
        with patch("aider.model_timing.time.perf_counter", side_effect=[10, 10.5, 13]):
            timing = ModelTiming("ollama_chat/local", stream=True)
            timing.record_content_chunk()
            timing.record_content_chunk()
            report = timing.report("completed")

        self.assertEqual(
            report,
            (
                "Model timing (ollama_chat/local): completed in 3.00s."
                " First content chunk: 0.50s. Content chunks: 2 (not tokens)."
            ),
        )

    def test_no_content_is_unavailable_not_zero(self):
        with patch("aider.model_timing.time.perf_counter", side_effect=[10, 12]):
            timing = ModelTiming("lm_studio/local", stream=True)
            report = timing.report("failed")

        self.assertIn("failed in 2.00s", report)
        self.assertIn("First content chunk: unavailable.", report)
        self.assertIn("Content chunks: 0 (not tokens).", report)

    def test_observed_zero_latency_is_not_unavailable(self):
        with patch("aider.model_timing.time.perf_counter", side_effect=[10, 10, 11]):
            timing = ModelTiming("ollama_chat/local", stream=True)
            timing.record_content_chunk()
            report = timing.report("cancelled")

        self.assertIn("First content chunk: 0.00s.", report)
        self.assertIn("cancelled in 1.00s", report)

    def test_non_streaming_has_no_chunk_measurement(self):
        with patch("aider.model_timing.time.perf_counter", side_effect=[10, 12]):
            timing = ModelTiming("ollama_chat/local", stream=False)
            report = timing.report("length-limited")

        self.assertEqual(report, "Model timing (ollama_chat/local): length-limited in 2.00s.")
