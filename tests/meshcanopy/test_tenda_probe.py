"""Tests for the command line tool."""

from __future__ import annotations

import os
from pathlib import Path
import stat
import subprocess
import sys
from unittest.mock import patch

from fake_router import BAD_TOKEN, GOOD_TOKEN, FakeNode, FakeRouter, host
import pytest
import tenda_probe

HOST = "127.0.0.1"
SCRIPT = Path(tenda_probe.__file__)


@pytest.fixture
def cli_router(router: FakeRouter):
    """Point the tool's own copy of the driver at the fake router."""
    with patch.object(tenda_probe.tenda_nova, "PORT", router.port):
        yield router


def login_frame(sequence: int, token: str) -> bytes:
    """Return a LOGIN request as documented, independent of the driver."""
    header = f"240007{sequence:02x}00d500241801000001000000"
    return bytes.fromhex(header) + b"\x0a\x20" + token.encode() + b"\x12\x00"


def test_find_tokens_keeps_order_and_drops_duplicates() -> None:
    frames = (
        login_frame(0x81, BAD_TOKEN),
        login_frame(0x0A, GOOD_TOKEN),
        login_frame(0x83, BAD_TOKEN),
    )
    capture = b"pcap-noise\n" + b"\x00junk".join(frames) + login_frame(1, "x" * 32)
    assert tenda_probe.find_tokens(capture) == [BAD_TOKEN, GOOD_TOKEN]


def test_save_and_load_tokens_keeps_other_entries_and_is_private(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(tenda_probe.ENV_KEY, raising=False)
    env = tmp_path / ".env"
    env.write_text("OTHER=1\nTENDA_TOKENS=old\n")
    env.chmod(0o644)
    tenda_probe.save_tokens([BAD_TOKEN, GOOD_TOKEN], env)
    assert tenda_probe.load_tokens(env) == [BAD_TOKEN, GOOD_TOKEN]
    assert "OTHER=1" in env.read_text()
    assert stat.S_IMODE(env.stat().st_mode) == 0o600


@pytest.mark.parametrize("line", ["", "TENDA_TOKENS=\n", "TENDA_TOKENS=short\n"])
def test_missing_or_malformed_tokens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    monkeypatch.delenv(tenda_probe.ENV_KEY, raising=False)
    env = tmp_path / ".env"
    env.write_text(line)
    with pytest.raises(tenda_probe.ProbeError) as error:
        tenda_probe.load_tokens(env)
    assert "short" not in str(error.value)


def test_save_tokens_refuses_symlink_and_cleans_up_on_failure(tmp_path: Path) -> None:
    target, env = tmp_path / "target", tmp_path / ".env"
    target.write_text("KEEP=1\n")
    env.symlink_to(target)
    with pytest.raises(tenda_probe.ProbeError, match="symbolic link"):
        tenda_probe.save_tokens([GOOD_TOKEN], env)
    assert target.read_text() == "KEEP=1\n"

    env.unlink()
    env.write_text("OTHER=1\n")
    with (
        patch.object(tenda_probe.os, "replace", side_effect=OSError),
        pytest.raises(OSError),
    ):
        tenda_probe.save_tokens([GOOD_TOKEN], env)
    assert env.read_text() == "OTHER=1\n"
    assert {path.name for path in tmp_path.iterdir()} == {"target", ".env"}


def test_probe_falls_back_to_second_token_and_hides_secrets(
    cli_router: FakeRouter, capsys: pytest.CaptureFixture[str]
) -> None:
    cli_router.nodes["east"] = FakeNode("SECRET-EAST", "Nova_SECRET-EAST", "192.0.2.4")
    cli_router.nodes["main"].signals["SECRET-EAST"] = -60
    cli_router.nodes["south"].name = "\x1b]0;x\x07Ost\r\n"
    tenda_probe.probe(HOST, [BAD_TOKEN, GOOD_TOKEN])
    text = capsys.readouterr().out
    assert "token 1/2: router rejected the login token" in text
    assert "token 2/2: accepted" in text
    assert "4 nodes, 5 clients" in text
    assert "- Nord: ip=192.0.2.1 online=1 main=1 fw=V1.0.0.44(13433)" in text
    assert "neighbor West: rssi_5g=-50" in text
    assert "neighbor (unnamed): rssi_5g=-60" in text
    for secret in ("SECRET", BAD_TOKEN, GOOD_TOKEN, "\x1b"):
        assert secret not in text


def test_probe_reports_rejected_tokens(cli_router: FakeRouter) -> None:
    with pytest.raises(tenda_probe.ProbeError, match="with any token"):
        tenda_probe.probe(HOST, [BAD_TOKEN])


def test_tokens_are_only_sent_to_local_addresses(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(tenda_probe.ENV_KEY, GOOD_TOKEN)
    with patch.object(tenda_probe.tenda_nova.socket, "create_connection") as connect:
        for action in ("hello", "probe"):
            monkeypatch.setattr(sys, "argv", ["tenda_probe.py", action, "router.lan"])
            assert tenda_probe.main() == 1
            assert "not a local IP address" in capsys.readouterr().err
    connect.assert_not_called()


def run_clients(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *options: str,
) -> str:
    """Run `clients` like the command line does and return its output."""
    monkeypatch.setenv(tenda_probe.ENV_KEY, GOOD_TOKEN)
    argv = ["tenda_probe.py", "clients", HOST, *options]
    monkeypatch.setattr(sys, "argv", argv)
    assert tenda_probe.main() == 0
    return capsys.readouterr().out


DEVICES = [
    host("SECRET-MAIN", 2, -50, "Laptop", "192.0.2.20"),
    host("SECRET-WEST", 1, None, "Plug", "192.0.2.21"),
    host("SECRET-SOUTH", 1, -81, "\x1b[2JCamera\r\n", "192.0.2.22"),
    host("SECRET-WEST", 2, -67, ip="192.0.2.23"),
    host("SECRET-WEST", 1, 0),
]


def test_clients_lists_weakest_first(
    cli_router: FakeRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli_router.extra_hosts = DEVICES
    text = run_clients(monkeypatch, capsys)
    assert text.splitlines()[2:] == [
        "Wi-Fi devices: 5, weakest first",
        "  signal  band     node  device",
        " -81 dBm  2.4 GHz  Süd   [2JCamera",
        " -67 dBm  5 GHz    West  192.0.2.23",
        " -50 dBm  5 GHz    Nord  Laptop",
        " unknown  2.4 GHz  West  Plug",
        " unknown  2.4 GHz  West  (unknown)",
        "",
        "Wired devices: 5",
    ]
    assert "\x1b" not in text and "\r" not in text


def test_clients_without_names_and_addresses(
    cli_router: FakeRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli_router.extra_hosts = DEVICES
    text = run_clients(monkeypatch, capsys, "--no-names")
    assert " -81 dBm  2.4 GHz  node 2  1" in text
    assert " -50 dBm  5 GHz    node 1  3" in text
    for private in ("Nord", "Süd", "West", "Laptop", "Plug", "Camera", "192.0.2."):
        assert private not in text


def test_clients_without_any_wifi_device(
    cli_router: FakeRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = run_clients(monkeypatch, capsys)
    assert "Wi-Fi devices: 0" in text
    assert "signal" not in text
    assert "Wired devices: 5" in text


def test_no_names_is_refused_for_other_actions(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["tenda_probe.py", "probe", HOST, "--no-names"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit):
        tenda_probe.main()
    assert "only applies to 'clients'" in capsys.readouterr().err


@pytest.mark.parametrize("action", ["hello", "probe", "clients"])
def test_runs_as_a_script_without_home_assistant(
    router: FakeRouter, action: str
) -> None:
    """A separate process, in which importing homeassistant fails."""
    code = (
        "import runpy, sys\n"
        "sys.modules['homeassistant'] = None\n"
        "script, drivers, port = sys.argv[1], sys.argv[2], int(sys.argv[3])\n"
        "sys.path.append(drivers)\n"
        "from drivers import tenda_nova\n"
        "tenda_nova.PORT = port\n"
        "sys.argv = [script, *sys.argv[4:]]\n"
        "runpy.run_path(script, run_name='__main__')\n"
    )
    package = SCRIPT.parents[1] / "custom_components" / "meshcanopy"
    result = subprocess.run(
        [sys.executable, "-c", code, SCRIPT, package, str(router.port), action, HOST],
        env={**os.environ, tenda_probe.ENV_KEY: GOOD_TOKEN},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, "")
    expected = {
        "hello": "GET_STA: status=0",
        "probe": "3 nodes, 5 clients",
        "clients": "Wired devices: 5",
    }
    assert expected[action] in result.stdout
