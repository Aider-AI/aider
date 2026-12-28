import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from aider import versioncheck


class FakeIO:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.output = []

    def tool_error(self, text):
        self.errors.append(text)

    def tool_warning(self, text):
        self.warnings.append(text)

    def tool_output(self, text):
        self.output.append(text)


def test_check_version_survives_unwritable_cache_dir(tmp_path, monkeypatch):
    io = FakeIO()
    cache = tmp_path / "readonly" / "versioncheck"
    monkeypatch.setattr(versioncheck, "VERSION_CHECK_FNAME", cache)
    response = MagicMock()
    response.json.return_value = {"info": {"version": versioncheck.aider.__version__}}
    monkeypatch.setattr("requests.get", lambda *a, **kw: response)

    with patch.object(Path, "mkdir", side_effect=PermissionError(13, "Permission denied", str(cache.parent))):
        assert versioncheck.check_version(io, just_check=True) is False

    assert io.warnings and "Unable to update version check cache" in io.warnings[0]
