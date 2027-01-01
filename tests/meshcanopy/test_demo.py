"""Tests for the safety checks of the demo script, without Home Assistant running."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
from types import ModuleType
from unittest.mock import patch

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "demo.py"
SLEEP = "import time; time.sleep(60)"


@pytest.fixture
def demo(tmp_path: Path) -> ModuleType:
    """Load the script with its own state directory."""
    spec = importlib.util.spec_from_file_location("demo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.STATE = tmp_path / "state"
    module.PID_FILE = module.STATE / "demo.pid"
    return module


def free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as server:
        return server.getsockname()[1]


def test_busy_port_aborts_before_anything_is_created(
    demo: ModuleType, socket_enabled: None
) -> None:
    with (
        socket.create_server(("127.0.0.1", 0)) as server,
        patch.object(demo.subprocess, "Popen") as popen,
        pytest.raises(SystemExit, match="in use"),
    ):
        demo.start(server.getsockname()[1])
    popen.assert_not_called()
    assert not demo.STATE.exists()


def test_http_settings_listen_on_loopback_only(demo: ModuleType) -> None:
    data = json.loads(demo.http_storage(1234))["data"]
    assert data["stable"]["server_host"] == ["127.0.0.1"]
    assert data["stable"]["server_port"] == 1234
    assert data["pending"] is None


LISTEN = (
    "import socket, time; s = socket.create_server(('127.0.0.1', {port})); "
    "time.sleep(60)"
)
RECOVERY = "print('Activating recovery mode', flush=True); " + SLEEP


@pytest.mark.parametrize(
    ("code", "failure", "match"),
    [
        (LISTEN, RuntimeError("setup failed"), "setup failed"),
        (LISTEN, KeyboardInterrupt(), None),
        (RECOVERY, None, "recovery mode"),
        # Something answers, but the spawned process does not listen.
        (SLEEP, None, "Another server"),
    ],
)
def test_failed_start_terminates_the_spawned_server(
    demo: ModuleType,
    socket_enabled: None,
    code: str,
    failure: BaseException | None,
    match: str | None,
) -> None:
    port = free_port()
    spawned = []
    popen = subprocess.Popen

    def spawn(*args, **kwargs) -> subprocess.Popen:
        spawned.append(popen(*args, **kwargs))
        return spawned[-1]

    def answer(self, path: str) -> dict:
        # Like the real server, answer only once it listens.
        if code == LISTEN and ("0100007F", port) not in demo.listeners(spawned[0].pid):
            raise ConnectionError
        if code == RECOVERY and not (demo.STATE / "demo.log").stat().st_size:
            raise ConnectionError
        return {}

    command = [sys.executable, "-c", code.format(port=port)]
    with (
        patch.object(demo, "server_command", return_value=command),
        patch.object(demo.subprocess, "Popen", spawn),
        patch.object(demo.Api, "call", answer),
        patch.object(demo, "configure", side_effect=failure),
        pytest.raises(type(failure) if failure else SystemExit, match=match),
    ):
        demo.start(port)
    assert spawned[0].poll() is not None


@pytest.mark.parametrize("own", [True, False])
def test_stop_signals_only_the_server_of_this_state_directory(
    demo: ModuleType, own: bool
) -> None:
    state = demo.STATE if own else demo.STATE.with_name("other")
    demo.STATE.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-c", SLEEP, str(SCRIPT), "serve", "--state", str(state)]
    )
    try:
        demo.PID_FILE.write_text(str(process.pid))
        # A terminated child stays a zombie, whose command line is empty.
        demo.stop()
        if own:
            assert process.wait(timeout=5) == -15
        else:
            assert process.poll() is None
        assert not demo.STATE.exists()
    finally:
        process.kill()
        process.wait()
