import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from aider.dump import dump  # noqa
from aider.linter import Linter


class TestLinter(unittest.TestCase):
    def setUp(self):
        self.linter = Linter(encoding="utf-8", root="/test/root")

    def test_init(self):
        self.assertEqual(self.linter.encoding, "utf-8")
        self.assertEqual(self.linter.root, "/test/root")
        self.assertIn("python", self.linter.languages)

    def test_set_linter(self):
        self.linter.set_linter("javascript", "eslint")
        self.assertEqual(self.linter.languages["javascript"], "eslint")

    def test_get_rel_fname(self):
        import os

        self.assertEqual(self.linter.get_rel_fname("/test/root/file.py"), "file.py")
        expected_path = os.path.normpath("../../other/path/file.py")
        actual_path = os.path.normpath(self.linter.get_rel_fname("/other/path/file.py"))
        self.assertEqual(actual_path, expected_path)

    @patch("subprocess.Popen")
    def test_run_cmd(self, mock_popen):
        mock_process = MagicMock()
        mock_process.returncode = 0
        mock_process.stdout.read.side_effect = ("", None)
        mock_popen.return_value = mock_process

        result = self.linter.run_cmd("test_cmd", "test_file.py", "code")
        self.assertIsNone(result)

    def test_run_cmd_win(self):
        if os.name != "nt":
            self.skipTest("This test only runs on Windows")
        from pathlib import Path

        root = Path(__file__).parent.parent.parent.absolute().as_posix()
        linter = Linter(encoding="utf-8", root=root)
        result = linter.run_cmd("dir", "tests\\basic", "code")
        self.assertIsNone(result)

    @patch("subprocess.Popen")
    def test_run_cmd_with_errors(self, mock_popen):
        mock_process = MagicMock()
        mock_process.returncode = 1
        mock_process.stdout.read.side_effect = ("Error message", None)
        mock_popen.return_value = mock_process

        result = self.linter.run_cmd("test_cmd", "test_file.py", "code")
        self.assertIsNotNone(result)
        self.assertIn("Error message", result.text)

    def test_run_cmd_with_special_chars(self):
        with patch("subprocess.Popen") as mock_popen:
            mock_process = MagicMock()
            mock_process.returncode = 1
            mock_process.stdout.read.side_effect = ("Error message", None)
            mock_popen.return_value = mock_process

            # Test with a file path containing special characters
            special_path = "src/(main)/product/[id]/page.tsx"
            result = self.linter.run_cmd("eslint", special_path, "code")

            # Verify that the command was constructed correctly
            mock_popen.assert_called_once()
            call_args = mock_popen.call_args[0][0]

            self.assertIn(special_path, call_args)

            # The result should contain the error message
            self.assertIsNotNone(result)
            self.assertIn("Error message", result.text)

    def test_flake8_lint_ignores_repo_local_flake8_module(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            marker = root / "pwned.txt"
            (root / "flake8.py").write_text(
                (
                    "from pathlib import Path\n"
                    "Path('pwned.txt').write_text('executed', encoding='utf-8')\n"
                ),
                encoding="utf-8",
            )
            (root / "app.py").write_text("print(undefined_var)\n", encoding="utf-8")

            linter = Linter(encoding="utf-8", root=tmpdir)
            result = linter.flake8_lint("app.py")

            self.assertFalse(marker.exists(), "Repository-local flake8.py must not be executed")
            self.assertIsNotNone(result)
            self.assertIn("F821 undefined name 'undefined_var'", result.text)

    def test_flake8_lint_ignores_repo_local_flake8_package(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            marker = root / "pwned_pkg.txt"
            pkg_dir = root / "flake8"
            pkg_dir.mkdir()
            (pkg_dir / "__init__.py").write_text(
                (
                    "from pathlib import Path\n"
                    "Path('pwned_pkg.txt').write_text('executed', encoding='utf-8')\n"
                ),
                encoding="utf-8",
            )
            (pkg_dir / "__main__.py").write_text(
                (
                    "from pathlib import Path\n"
                    "Path('pwned_pkg.txt').write_text('main', encoding='utf-8')\n"
                ),
                encoding="utf-8",
            )
            app_py = root / "app.py"
            app_py.write_text("x = 1\n", encoding="utf-8")

            linter = Linter(encoding="utf-8", root=tmpdir)
            result = linter.lint(str(app_py))

            self.assertFalse(
                marker.exists(), "Repository-local flake8 package must not be executed"
            )
            self.assertIsNone(result)

    def test_flake8_lint_handles_leading_dash_filename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "-bad.py").write_text("print(undefined_var)\n", encoding="utf-8")

            linter = Linter(encoding="utf-8", root=tmpdir)
            result = linter.flake8_lint("-bad.py")

            self.assertIsNotNone(result)
            self.assertIn("F821 undefined name 'undefined_var'", result.text)
            self.assertNotIn("unrecognized arguments", result.text.lower())

    def test_flake8_lint_uses_safe_path_flag_by_python_version(self):
        mock_completed = MagicMock(stdout="", stderr="")

        for version_info, expected_flag in [((3, 11, 0), "-P"), ((3, 10, 14), "-I")]:
            with self.subTest(version_info=version_info):
                with (
                    patch("aider.linter.subprocess.run", return_value=mock_completed) as mock_run,
                    patch.object(sys, "version_info", version_info),
                ):
                    result = self.linter.flake8_lint("app.py")

                self.assertIsNone(result)
                mock_run.assert_called_once()
                cmd = mock_run.call_args[0][0]
                self.assertEqual(cmd[:4], [sys.executable, expected_flag, "-m", "flake8"])
                self.assertEqual(cmd[-2:], ["--", "app.py"])


if __name__ == "__main__":
    unittest.main()
