import pytest


def test_file_selector_includes_untracked_file_already_in_chat():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_string(
        """
from types import SimpleNamespace
from unittest.mock import Mock

from aider.gui import GUI

gui = GUI.__new__(GUI)
gui.coder = Mock()
gui.coder.get_all_relative_files.return_value = ["tracked.py"]
gui.coder.get_inchat_relative_files.return_value = ["untracked.py"]
gui.state = SimpleNamespace(initial_inchat_files=["untracked.py"])
gui.prompt_pending = lambda: False
gui.do_add_files()
"""
    ).run(timeout=20)

    assert not app.exception
    assert app.multiselect[0].options == ["tracked.py", "untracked.py"]
    assert app.multiselect[0].value == ["untracked.py"]
