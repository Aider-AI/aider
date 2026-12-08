import subprocess
import sys

import pytest

from aider import utils


@pytest.mark.parametrize("error", [KeyboardInterrupt, OSError])
def test_run_install_reaps_child_when_progress_is_interrupted(monkeypatch, error):
    processes = []
    real_popen = subprocess.Popen

    def start_process(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        processes.append(process)
        return process

    class InterruptedSpinner:
        ended = False

        def __init__(self, text):
            pass

        def step(self):
            raise error("progress interrupted")

        def end(self):
            self.ended = True

    spinner = InterruptedSpinner("Installing...")
    monkeypatch.setattr(utils, "Spinner", lambda text: spinner)
    monkeypatch.setattr(subprocess, "Popen", start_process)
    # The test runs a Python child, without installing packages or invoking ensurepip.
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: None)
    command = [sys.executable, "-c", "import time; print('ready', flush=True); time.sleep(30)"]

    try:
        with pytest.raises(error, match="progress interrupted"):
            utils.run_install(command)

        process = processes[0]
        assert process.poll() is not None
        assert process.stdout.closed
        assert spinner.ended
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
            process.stdout.close()


@pytest.mark.parametrize("exit_code, success", [(0, True), (1, False)])
def test_run_install_preserves_child_output_and_exit_status(monkeypatch, exit_code, success):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: None)
    command = [
        sys.executable,
        "-c",
        f"import sys; print('installer output'); sys.exit({exit_code})",
    ]

    result, output = utils.run_install(command)

    assert result is success
    assert output == "installer output\n"
