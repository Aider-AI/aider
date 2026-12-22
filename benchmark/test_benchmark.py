# flake8: noqa: E501

import json
import unittest

import pytest
from benchmark import cleanup_test_output, run_test_real, summarize_results


def test_runner_exception_is_excluded_from_completed_stats(tmp_path):
    practice = tmp_path / "python" / "exercises" / "practice"
    completed = practice / "completed"
    interrupted = practice / "interrupted"
    for exercise in (completed, interrupted):
        exercise.mkdir(parents=True)
    (completed / ".aider.results.json").write_text(json.dumps({"tests_outcomes": [True]}))
    (interrupted / ".aider.results.json").write_text(json.dumps({"exception": "Runner failed"}))

    result = summarize_results(tmp_path)
    assert result.total_tests == 2
    assert result.completed_tests == 1
    assert result.pass_rate_1 == "100.0"


def test_runner_exception_is_not_reused_on_resume(tmp_path):
    cache = tmp_path / ".aider.results.json"
    cache.write_text(json.dumps({"exception": "Runner failed"}))
    settings = {
        "original_dname": tmp_path,
        "testdir": tmp_path,
        "model_name": "test-model",
        "edit_format": "whole",
        "tries": 1,
        "no_unit_tests": False,
        "no_aider": True,
        "verbose": False,
        "commit_hash": None,
        "replay": None,
        "editor_model": None,
        "editor_edit_format": None,
    }
    with pytest.raises(ValueError, match="No config file found"):
        run_test_real(**settings)

    completed = {"tests_outcomes": [False]}
    cache.write_text(json.dumps(completed))
    assert run_test_real(**settings) == completed


class TestCleanupTestOutput(unittest.TestCase):
    def test_cleanup_test_output(self):
        # Test case with timing info
        output = "Ran 5 tests in 0.003s\nOK"
        expected = "\nOK"
        self.assertEqual(cleanup_test_output(output), expected)

        # Test case without timing info
        output = "OK"
        expected = "OK"
        self.assertEqual(cleanup_test_output(output), expected)

    def test_cleanup_test_output_lines(self):
        # Test case with timing info
        output = """F
======================================================================
FAIL: test_cleanup_test_output (test_benchmark.TestCleanupTestOutput.test_cleanup_test_output)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/gauthier/Projects/aider/benchmark/test_benchmark.py", line 14, in test_cleanup_test_output
    self.assertEqual(cleanup_test_output(output), expected)
AssertionError: 'OK' != 'OKx'
- OK
+ OKx
?   +
"""

        expected = """F
====
FAIL: test_cleanup_test_output (test_benchmark.TestCleanupTestOutput.test_cleanup_test_output)
----
Traceback (most recent call last):
  File "/Users/gauthier/Projects/aider/benchmark/test_benchmark.py", line 14, in test_cleanup_test_output
    self.assertEqual(cleanup_test_output(output), expected)
AssertionError: 'OK' != 'OKx'
- OK
+ OKx
?   +
"""
        self.assertEqual(cleanup_test_output(output), expected)
