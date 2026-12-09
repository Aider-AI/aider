import shlex
import subprocess
import sys
from contextlib import suppress

import psutil
import pytest

from aider import run_cmd as run_cmd_module
from aider.run_cmd import run_cmd


def test_run_cmd_echo():
    command = "echo Hello, World!"
    exit_code, output = run_cmd(command)

    assert exit_code == 0
    assert output.strip() == "Hello, World!"


@pytest.mark.parametrize("error", [KeyboardInterrupt, BrokenPipeError])
def test_run_cmd_cleans_up_when_streaming_fails(monkeypatch, error):
    args = [sys.executable, "-c", "import time; print('ready', flush=True); time.sleep(30)"]
    command = subprocess.list2cmdline(args) if sys.platform == "win32" else shlex.join(args)
    popen = subprocess.Popen
    process = None
    children = []

    def launch(*args, **kwargs):
        nonlocal process
        process = popen(*args, **kwargs)
        return process

    def interrupt(*args, **kwargs):
        children.extend(psutil.Process(process.pid).children(recursive=True))
        raise error("output interrupted")

    monkeypatch.setattr(run_cmd_module, "get_windows_parent_process_name", lambda: None)
    monkeypatch.setattr(run_cmd_module.subprocess, "Popen", launch)
    monkeypatch.setattr(run_cmd_module, "print", interrupt, raising=False)

    try:
        if error is KeyboardInterrupt:
            with pytest.raises(KeyboardInterrupt, match="output interrupted"):
                run_cmd(command)
        else:
            assert run_cmd(command) == (1, "output interrupted")

        assert children
        assert process.returncode is not None
        assert process.stdout.closed
        _, alive = psutil.wait_procs(children, timeout=2)
        for child in alive:
            with suppress(psutil.NoSuchProcess):
                assert child.status() == psutil.STATUS_ZOMBIE
    finally:
        for child in reversed(children):
            with suppress(psutil.NoSuchProcess):
                child.kill()
        if process is not None:
            process.kill()
            process.wait(timeout=5)
            process.stdout.close()
