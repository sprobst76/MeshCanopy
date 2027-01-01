#!/usr/bin/env python3
"""Read-only probe for the local Tenda Nova protocol on TCP 9000.

  extract CAPTURE   pull login token(s) out of a PCAPdroid capture into .env
  hello HOST        unauthenticated handshake (GET_STA) only
  probe HOST        log in, then list mesh nodes and client counts

Tokens are read from TENDA_TOKENS (environment or .env) and are never printed.
Serial numbers are never printed either. The output does contain node names and
local IP addresses.

HOST must be a literal local IP address: the protocol is unencrypted and does
not authenticate the router, so whatever answers there receives the tokens.

Needs Python 3.12 or later and the complete repository, because the protocol code
is shared with the integration (custom_components/meshcanopy/drivers). Home
Assistant is not needed.
"""

import argparse
import os
from pathlib import Path
import re
import sys
import tempfile

if sys.version_info < (3, 12):  # noqa: UP036 - a clear message for older versions
    sys.exit("ERROR: Python 3.12 or later is required")

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.append(str(REPOSITORY / "custom_components" / "meshcanopy"))

from drivers import tenda_nova  # noqa: E402
from drivers.base import (  # noqa: E402
    MeshAuthError,
    MeshConnectionError,
    MeshError,
    MeshNode,
    MeshProtocolError,
)
from drivers.wire import build_request  # noqa: E402

ENV_FILE = REPOSITORY / ".env"
ENV_KEY = "TENDA_TOKENS"


class ProbeError(Exception):
    """An error with a message for the user."""


def _login_frame_pattern() -> re.Pattern[bytes]:
    """Match a complete LOGIN request with any sequence number (byte 3)."""
    placeholder = "x" * 32
    frame = build_request(0, *tenda_nova.LOGIN, tenda_nova.login_payload(placeholder))
    rest = re.escape(frame[4:]).replace(placeholder.encode(), rb"([0-9a-fA-F]{32})")
    return re.compile(re.escape(frame[:3]) + b"." + rest, re.DOTALL)


def find_tokens(capture: bytes) -> list[str]:
    """Return the distinct tokens of all LOGIN requests in order."""
    found = [token.decode("ascii") for token in _login_frame_pattern().findall(capture)]
    return list(dict.fromkeys(found))


def save_tokens(tokens: list[str], env_file: Path) -> None:
    """Replace the token line atomically; the file is never readable by others."""
    if env_file.is_symlink():
        raise ProbeError(f"{env_file} is a symbolic link; refusing to write tokens")
    lines = env_file.read_text().splitlines() if env_file.exists() else []
    lines = [line for line in lines if not line.startswith(f"{ENV_KEY}=")]
    lines.append(f"{ENV_KEY}={','.join(tokens)}")
    # mkstemp creates the file exclusively and with mode 0600. The prefix keeps a
    # leftover covered by the .env.* ignore rule.
    descriptor, temporary = tempfile.mkstemp(prefix=".env.", dir=env_file.parent)
    try:
        with os.fdopen(descriptor, "w") as handle:
            handle.write("\n".join(lines) + "\n")
        os.replace(temporary, env_file)
    except BaseException:
        os.unlink(temporary)
        raise


def load_tokens(env_file: Path) -> list[str]:
    """Read the tokens from the environment or the .env file."""
    raw = os.environ.get(ENV_KEY, "")
    if not raw and env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith(f"{ENV_KEY}="):
                raw = line.partition("=")[2]
    tokens = [token.strip() for token in raw.split(",") if token.strip()]
    if not tokens:
        raise ProbeError(f"{ENV_KEY} is not set; run 'extract' first")
    if not all(tenda_nova.is_valid_token(token) for token in tokens):
        raise ProbeError(f"{ENV_KEY} must hold 32-hex tokens, comma separated")
    return tokens


def probe(host: str, tokens: list[str]) -> None:
    """Report the mesh, trying each token on a fresh connection."""
    for number, token in enumerate(tokens, 1):
        label = f"token {number}/{len(tokens)}"
        try:
            nodes = tenda_nova.TendaNovaDriver(host, token).fetch()
        except (MeshAuthError, MeshConnectionError, MeshProtocolError) as error:
            print(f"{label}: {error}")
        else:
            print(f"{label}: accepted")
            report(nodes)
            return
    raise ProbeError("could not read the mesh with any token")


def report(nodes: dict[str, MeshNode]) -> None:
    """Print all nodes; their strings are already cleaned by the driver."""
    clients = sum(node.clients for node in nodes.values())
    print(f"\n{len(nodes)} nodes, {clients} clients")
    for node in nodes.values():
        print(
            f"- {node.name or '(unnamed)'}: ip={node.ip or ''} online={int(node.online)} "
            f"main={int(node.is_main)} fw={node.firmware or ''} model={node.model or ''} "
            f"clients={node.clients} (wifi={node.clients_wifi} wired={node.clients_wired})"
        )
        for neighbor_id, rssi in node.signals_5ghz.items():
            neighbor = nodes.get(neighbor_id)
            name = (neighbor.name or "(unnamed)") if neighbor else "?"
            print(f"    neighbor {name}: rssi_5g={'unknown' if rssi is None else rssi}")


def main() -> int:
    """Run the command line interface."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=("extract", "hello", "probe"))
    parser.add_argument("target", help="capture file (extract) or router IP")
    args = parser.parse_args()
    try:
        if args.action == "extract":
            tokens = find_tokens(Path(args.target).read_bytes())
            if not tokens:
                raise ProbeError("no LOGIN frame with a 32-hex token in this capture")
            save_tokens(tokens, ENV_FILE)
            print(f"{len(tokens)} token(s) saved to {ENV_FILE}")
        elif args.action == "hello":
            print(f"GET_STA: status={tenda_nova.hello(args.target)}")
        else:
            probe(args.target, load_tokens(ENV_FILE))
    except (ProbeError, MeshError, OSError, UnicodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
