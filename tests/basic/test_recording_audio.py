import importlib.util
import json
import os
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch


def load_recording_audio():
    script = Path(__file__).resolve().parents[2] / "scripts" / "recording_audio.py"
    spec = importlib.util.spec_from_file_location("recording_audio", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestRecordingAudioCache(unittest.TestCase):
    def run_dry_run(self, tmp, present_files):
        """present_files maps timestamp key -> bytes to write (omit = missing)."""
        recording_audio = load_recording_audio()

        markdown = Path(tmp) / "clip.md"
        markdown.write_text(
            "## Commentary\n- 0:01 Missing sentence\n- 0:05 Valid sentence\n"
        )
        output_dir = Path(tmp) / "out" / "clip"
        output_dir.mkdir(parents=True)
        (output_dir / "metadata.json").write_text(
            json.dumps({"00-01": "Missing sentence", "00-05": "Valid sentence"})
        )
        for key, content in present_files.items():
            (output_dir / f"{key}.mp3").write_bytes(content)

        argv = [
            "recording_audio.py",
            str(markdown),
            "--output-dir",
            str(Path(tmp) / "out"),
            "--dry-run",
        ]
        stdout = StringIO()
        with patch.object(sys, "argv", argv), patch("sys.stdout", stdout):
            recording_audio.main()
        return stdout.getvalue()

    def test_missing_mp3_is_regenerated_despite_matching_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self.run_dry_run(tmp, {"00-05": b"fake-mp3-bytes"})
        # Only the missing clip is scheduled; the valid one is kept.
        self.assertEqual(output.count("Would generate"), 1)
        self.assertIn(os.path.join("clip", "00-01.mp3"), output)
        self.assertEqual(output.count("already exists with correct content"), 1)

    def test_empty_mp3_is_regenerated_despite_matching_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self.run_dry_run(tmp, {"00-01": b"", "00-05": b"fake-mp3-bytes"})
        self.assertEqual(output.count("Would generate"), 1)
        self.assertIn(os.path.join("clip", "00-01.mp3"), output)
        self.assertEqual(output.count("already exists with correct content"), 1)

    def test_present_mp3s_with_matching_metadata_are_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self.run_dry_run(
                tmp, {"00-01": b"fake-mp3-bytes", "00-05": b"fake-mp3-bytes"}
            )
        self.assertNotIn("Would generate", output)
        self.assertEqual(output.count("already exists with correct content"), 2)


if __name__ == "__main__":
    unittest.main()
