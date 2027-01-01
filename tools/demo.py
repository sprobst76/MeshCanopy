"""Run a throwaway Home Assistant with a simulated mesh and the example dashboard.

    uv run tools/demo.py start
    uv run tools/demo.py stop

The first start downloads the Home Assistant frontend.
Everything listens on 127.0.0.1 only and all names, signals and addresses are made up.
The configuration lives in a temporary directory that "stop" removes
(override with MESHCANOPY_DEMO_DIR, which must not exist yet).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib import error, parse, request

REPO = Path(__file__).resolve().parents[1]
STATE = Path(
    os.environ.get("MESHCANOPY_DEMO_DIR")
    or Path(tempfile.gettempdir()) / f"meshcanopy-demo-{os.getuid()}"
)
PID_FILE = STATE / "demo.pid"
DASHBOARD_PATH = "mesh-demo"
LOOPBACK = "0100007F"  # 127.0.0.1 in /proc/net/tcp
NODES = ("Library", "Observatory", "Attic")

CONFIGURATION = """\
homeassistant:
  name: Demo
  latitude: 0
  longitude: 0
  elevation: 0
  unit_system: metric
  time_zone: UTC
  auth_providers:
    - type: trusted_networks
      trusted_networks:
        - 127.0.0.1/32
      allow_bypass_login: true
    - type: homeassistant
frontend:
history:
lovelace:
  dashboards:
    {path}:
      mode: yaml
      title: Mesh
      icon: mdi:router-wireless
      filename: dashboard.yaml
"""


def dashboard() -> str:
    """Return the English example, filled in for the three demo nodes."""
    import yaml

    text = (REPO / "examples" / "dashboard.en.yaml").read_text(encoding="utf-8")
    first, second, third = NODES
    text = text.replace("node_1", first.lower()).replace("node_2", second.lower())
    text = text.replace("Node 1", first).replace("Node 2", second)
    config = yaml.safe_load(text)
    config["views"][0]["max_columns"] = 4  # history beside the nodes
    sections = config["views"][0]["sections"]
    extra = json.dumps(sections[1]).replace(second.lower(), third.lower())
    sections.insert(2, json.loads(extra.replace(second, third)))
    for card in sections[-1]["cards"]:
        if card["type"] != "history-graph":
            continue
        card["hours_to_show"] = 0.05  # three minutes
        if card["title"] in ("Online state", "Clients", "Weakest signal"):
            entity = card["entities"][-1]["entity"].replace(
                second.lower(), third.lower()
            )
            card["entities"].append({"entity": entity, "name": third})
    return yaml.safe_dump(config, sort_keys=False)


def simulated_router():
    """Start the fake router of the tests with an invented home."""
    sys.path[:0] = [str(REPO), str(REPO / "tests" / "meshcanopy")]
    from fake_router import FakeNode, FakeRouter, host

    router = FakeRouter()
    serials = [f"DEMO-{name.upper()}" for name in NODES]
    library, observatory, attic = serials
    neighbors = {
        library: {observatory: -50, attic: -70},
        observatory: {library: -50, attic: -60},
        attic: {library: -70, observatory: -60},
    }
    router.nodes = {
        serial: FakeNode(
            serial,
            name,
            f"192.0.2.{number}",
            main=serial == library,
            signals=neighbors[serial],
        )
        for number, (serial, name) in enumerate(zip(serials, NODES, strict=True), 1)
    }
    # Per node: (connection, signal); 0 is wired, 1 is 2.4 GHz, 2 is 5 GHz.
    clients = {
        library: [(0, None), (0, None), (2, -40), (2, -50), (2, -60), (1, -65)],
        observatory: [(0, None), (2, -45), (2, -70), (1, -60)],
        attic: [(2, -65), (1, -80), (1, -85)],
    }
    router.extra_hosts = [
        host(serial, connection, rssi, f"device-{serial[5:].lower()}-{index}")
        for serial, entries in clients.items()
        for index, (connection, rssi) in enumerate(entries, 1)
    ]
    return router


def serve(port: int) -> None:
    """Run the router and Home Assistant in this process until SIGTERM."""
    router = simulated_router()
    from custom_components.meshcanopy.drivers import tenda_nova
    from homeassistant.__main__ import main as hass_main

    tenda_nova.PORT = router.port
    (STATE / "router.json").write_text(json.dumps({"token": router.token}))
    sys.argv = ["hass", "--config", str(STATE)]
    try:
        hass_main()
    finally:
        router.close()


class Api:
    """Just enough of the Home Assistant HTTP API for the setup."""

    def __init__(self, base: str) -> None:
        """Talk to this base URL without any proxy."""
        self.base = base
        self.token = ""
        self._opener = request.build_opener(request.ProxyHandler({}))

    def call(self, path: str, data: dict | None = None, form: bool = False) -> dict:
        """GET, or POST if there is data."""
        headers = {}
        body = None
        if data is not None:
            if form:
                body = parse.urlencode(data).encode()
            else:
                body = json.dumps(data).encode()
                headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = request.Request(self.base + path, body, headers)
        with self._opener.open(req, timeout=60) as response:
            return json.loads(response.read() or b"{}")


def configure(api: Api) -> None:
    """Do the onboarding and add the integration."""
    client_id = f"{api.base}/"
    auth = api.call(
        "/api/onboarding/users",
        {
            "client_id": client_id,
            "name": "Demo",
            "username": "demo",
            "password": secrets.token_urlsafe(24),
            "language": "en",
        },
    )
    api.token = api.call(
        "/auth/token",
        {
            "client_id": client_id,
            "grant_type": "authorization_code",
            "code": auth["auth_code"],
        },
        form=True,
    )["access_token"]
    api.call("/api/onboarding/core_config", {})
    api.call("/api/onboarding/analytics", {})
    api.call(
        "/api/onboarding/integration",
        {"client_id": client_id, "redirect_uri": client_id},
    )
    flow = api.call("/api/config/config_entries/flow", {"handler": "meshcanopy"})
    router_token = json.loads((STATE / "router.json").read_text())["token"]
    result = api.call(
        f"/api/config/config_entries/flow/{flow['flow_id']}",
        {"host": "127.0.0.1", "token": router_token},
    )
    if result.get("type") != "create_entry":
        raise RuntimeError(f"integration setup failed: {result.get('errors')}")


def http_storage(port: int) -> str:
    """Return the stored HTTP settings of Home Assistant.

    An "http:" section in YAML would only be a trial that Home Assistant reverts
    after five minutes to its default, which listens on all interfaces.
    """
    from homeassistant.components.http.config import HTTP_STORAGE_SCHEMA

    stable = HTTP_STORAGE_SCHEMA({"server_host": ["127.0.0.1"], "server_port": port})
    return json.dumps(
        {
            "version": 2,
            "minor_version": 2,
            "key": "http",
            "data": {"stable": stable, "pending": None, "yaml_migration_done": True},
        }
    )


def server_command(port: int) -> list[str]:
    """Run "serve" with the frontend that the installed Home Assistant asks for.

    "uv run" stays the parent, so its temporary environment lives as long as
    the server. It passes SIGTERM on to its child.
    """
    import homeassistant.components

    frontend = Path(homeassistant.components.__path__[0], "frontend", "manifest.json")
    command = ["uv", "run", "--project", str(REPO)]
    for requirement in json.loads(frontend.read_text())["requirements"]:
        command += ["--with", requirement]
    command += ["python", str(Path(__file__).resolve()), "serve", "--port", str(port)]
    command += ["--state", str(STATE)]  # "stop" recognises its server by this
    return command


def port_is_free(port: int) -> bool:
    """Tell whether Home Assistant could listen on this port of 127.0.0.1."""
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def listeners(session: int) -> set[tuple[str, int]]:
    """Return address and port of every TCP listener of this process session."""
    inodes = set()
    for process in Path("/proc").glob("[0-9]*"):
        try:
            # The command name in parentheses may contain spaces.
            fields = (process / "stat").read_text().rpartition(")")[2].split()
            if int(fields[3]) != session:
                continue
            for fd in (process / "fd").iterdir():
                inodes.add(os.readlink(fd))
        except OSError:
            continue  # gone in the meantime
    found = set()
    for table in ("tcp", "tcp6"):
        for line in Path("/proc/net", table).read_text().splitlines()[1:]:
            fields = line.split()
            if fields[3] == "0A" and f"socket:[{fields[9]}]" in inodes:
                address, port = fields[1].split(":")
                found.add((address, int(port, 16)))
    return found


def check_exposure(session: int) -> None:
    """Abort if the server left the configuration that keeps it local."""
    log = (STATE / "demo.log").read_text(errors="replace")
    if "ctivating recovery mode" in log or "Starting in recovery mode" in log:
        sys.exit(f"Home Assistant fell into recovery mode, see {STATE / 'demo.log'}")
    if any(address != LOOPBACK for address, _ in listeners(session)):
        sys.exit("Home Assistant listens beyond 127.0.0.1")


def terminate(process: subprocess.Popen) -> None:
    """Stop the whole session of a server that 'start' has just spawned."""
    deadline = time.monotonic() + 60
    sig = signal.SIGTERM
    while True:
        process.poll()  # reap it, or the group never empties
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            return
        sig = 0 if time.monotonic() < deadline else signal.SIGKILL
        time.sleep(0.2)


def start(port: int) -> None:
    """Create the configuration, run Home Assistant in the background, set it up."""
    if STATE.exists():
        sys.exit(f"{STATE} exists already, run 'stop' first")
    # With a taken port, Home Assistant would recover by listening on all interfaces.
    if not port_is_free(port):
        sys.exit(f"Port {port} is in use, choose another one with --port")
    STATE.mkdir(mode=0o700, parents=True)
    (STATE / "custom_components").symlink_to(REPO / "custom_components")
    (STATE / "configuration.yaml").write_text(CONFIGURATION.format(path=DASHBOARD_PATH))
    (STATE / ".storage").mkdir()
    (STATE / ".storage" / "http").write_text(http_storage(port))
    (STATE / "dashboard.yaml").write_text(dashboard(), encoding="utf-8")

    with (STATE / "demo.log").open("wb") as log:
        process = subprocess.Popen(
            server_command(port),
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    try:
        PID_FILE.write_text(str(process.pid))
        api = Api(f"http://127.0.0.1:{port}")
        wait_until_up(process, api, port)
        configure(api)
        check_exposure(process.pid)
    except BaseException:
        terminate(process)
        raise
    print(f"Running: {api.base}/{DASHBOARD_PATH}/mesh (PID {process.pid})")


def wait_until_up(process: subprocess.Popen, api: Api, port: int) -> None:
    """Wait until the spawned server, and no other one, answers."""
    deadline = time.monotonic() + 300
    while True:
        if process.poll() is not None or time.monotonic() > deadline:
            sys.exit(f"Home Assistant did not start, see {STATE / 'demo.log'}")
        check_exposure(process.pid)
        try:
            api.call("/api/onboarding")
            break
        except (error.URLError, ConnectionError, TimeoutError):
            time.sleep(1)
    check_exposure(process.pid)  # it may have changed while the request ran
    if (LOOPBACK, port) not in listeners(process.pid):
        sys.exit(f"Another server answers on port {port}")


def running(pid: int) -> bool:
    """Tell whether this PID still is the demo server of this state directory."""
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return False
    if str(Path(__file__).resolve()).encode() not in cmdline or b"serve" not in cmdline:
        return False
    return (b"--state", os.fsencode(STATE)) in zip(cmdline, cmdline[1:], strict=False)


def stop() -> None:
    """Stop the process that 'start' created and remove its directory."""
    if not PID_FILE.is_file():
        sys.exit("No demo is running")
    pid = int(PID_FILE.read_text())
    if running(pid):
        os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + 60
        while running(pid):
            if time.monotonic() > deadline:
                sys.exit(f"PID {pid} did not stop, {STATE} is kept")
            time.sleep(0.5)
    shutil.rmtree(STATE)
    print("Stopped")


def main() -> None:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("start", "stop", "serve"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--state", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.state:
        global STATE, PID_FILE
        STATE, PID_FILE = args.state, args.state / "demo.pid"
    if args.action == "start":
        start(args.port)
    elif args.action == "stop":
        stop()
    else:
        serve(args.port)


if __name__ == "__main__":
    main()
