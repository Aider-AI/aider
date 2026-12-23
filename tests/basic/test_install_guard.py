import unittest
from unittest.mock import patch

from aider import utils, versioncheck
from aider.io import InputOutput
from aider.scrape import install_playwright


@patch("aider.utils.platform.system", return_value="Linux")
@patch("aider.utils.run_install", return_value=(True, ""))
class TestInstallGuard(unittest.TestCase):
    def setUp(self):
        self.io = InputOutput(pretty=False, yes=True)

    def test_yes_always_does_not_install_an_extra(self, run_install, _system):
        utils.check_pip_install_extra(self.io, None, "Install?", ["somepkg"])
        run_install.assert_not_called()

    def test_upgrade_command_still_installs(self, run_install, _system):
        with self.assertRaises(SystemExit):
            versioncheck.install_upgrade(self.io)
        run_install.assert_called_once()

    def test_main_branch_command_still_installs(self, run_install, _system):
        versioncheck.install_from_main_branch(self.io)
        run_install.assert_called_once()

    def test_startup_version_check_does_not_install(self, run_install, _system):
        versioncheck.install_upgrade(self.io, latest_version="999.0.0")
        run_install.assert_not_called()


class TestPlaywrightGuard(unittest.TestCase):
    @patch("aider.scrape.has_playwright", return_value=(False, False))
    @patch("aider.scrape.utils.run_install")
    def test_yes_always_does_not_install_playwright(self, run_install, _has):
        install_playwright(InputOutput(pretty=False, yes=True))
        run_install.assert_not_called()


if __name__ == "__main__":
    unittest.main()
