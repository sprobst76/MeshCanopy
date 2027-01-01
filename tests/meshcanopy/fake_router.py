"""A TCP server that speaks the read-only part of the Tenda protocol.

All serial numbers, tokens and addresses are made up.
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dataclass_field
import socket
import threading

GOOD_TOKEN = "ab" * 16
NEW_TOKEN = "cd" * 16
BAD_TOKEN = "00" * 16

READ_COMMANDS = {(0x18, 0x00), (0x18, 0x01), (0x11, 0x00), (0x14, 0x00)}


def varint(value: int) -> bytes:
    """Encode an int; negative values use 64 bit two's complement."""
    value &= (1 << 64) - 1
    out = b""
    while value > 0x7F:
        out += bytes([value & 0x7F | 0x80])
        value >>= 7
    return out + bytes([value])


def field(number: int, value: int | bytes | str) -> bytes:
    """Encode one protobuf field."""
    if isinstance(value, int):
        return varint(number << 3) + varint(value)
    if isinstance(value, str):
        value = value.encode()
    return varint(number << 3 | 2) + varint(len(value)) + value


def host(
    serial: str,
    connection: int = 0,
    signal: int | None = None,
    name: str | None = None,
    ip: str | None = None,
) -> bytes:
    """Encode one HostList entry of the node with this serial number."""
    data = [(1, ip), (3, connection or None), (4, serial), (9, signal), (10, name)]
    return field(1, b"".join(field(n, v) for n, v in data if v is not None))


@dataclass
class FakeNode:
    """One mesh node."""

    serial: str
    name: str
    ip: str
    clients: int = 0
    main: bool = False
    online: bool = True
    firmware: str = "V1.0.0.44(13433)"
    signals: dict[str, int] = dataclass_field(default_factory=dict)

    def encode(self) -> bytes:
        """Encode as NodeStatus record."""
        if not self.online:
            # Documented for the MW5: zeros and empty strings, no version.
            data = [(1, self.serial), (2, 0), (3, 0), (4, ""), (6, ""), (8, "")]
            return field(1, b"".join(field(n, v) for n, v in data))
        data = [
            (1, self.serial),
            (2, int(self.main)),
            (3, 1),
            (4, self.name),
            (6, "MW12v1"),
            (7, self.firmware),
            (8, self.ip),
        ]
        out = b"".join(field(n, v) for n, v in data)
        for serial, rssi in self.signals.items():
            out += field(13, field(1, serial) + field(2, 0) + field(3, rssi))
        return field(1, out)


class FakeRouter:
    """Serves a made-up mesh of three nodes."""

    def __init__(self) -> None:
        """Start listening on a free local port."""
        self.token = GOOD_TOKEN
        self.login_status = -1
        self.nodes = {
            "main": FakeNode(
                "SECRET-MAIN",
                "Nord",
                "192.0.2.1",
                clients=3,
                main=True,
                signals={"SECRET-SOUTH": 0, "SECRET-WEST": -50},
            ),
            "south": FakeNode(
                "SECRET-SOUTH",
                "Süd",
                "192.0.2.2",
                clients=2,
                signals={"SECRET-MAIN": 0},
            ),
            "west": FakeNode(
                "SECRET-WEST",
                "West",
                "192.0.2.3",
                signals={"SECRET-MAIN": -40},
            ),
        }
        self.extra_hosts: list[bytes] = []
        self.commands: list[tuple[int, int]] = []
        self._server = socket.create_server(("127.0.0.1", 0))
        self.port = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve)
        self._thread.start()

    def close(self) -> None:
        """Stop listening."""
        # shutdown() wakes up the blocking accept() call, close() alone does not.
        self._server.shutdown(socket.SHUT_RDWR)
        self._server.close()
        self._thread.join(timeout=5)

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._server.accept()
            except OSError:
                return
            with connection, connection.makefile("rb") as stream:
                while header := stream.read(16):
                    payload = stream.read(int.from_bytes(header[6:8], "big"))
                    cmd = (header[8], header[9])
                    self.commands.append(cmd)
                    body = self._answer(cmd, payload)
                    connection.sendall(
                        b"\x24\x00\x06"
                        + header[3:4]
                        + b"\x00\xd5"
                        + len(body).to_bytes(2, "big")
                        + bytes([*cmd, 0, 0, 0, 0, 0, 0])
                        + body
                    )

    def _answer(self, cmd: tuple[int, int], payload: bytes) -> bytes:
        status = 0
        body = b""
        if cmd == (0x18, 0x01):
            if payload != b"\x0a\x20" + self.token.encode() + b"\x12\x00":
                status = self.login_status
        elif cmd == (0x11, 0x00):
            body = b"".join(node.encode() for node in self.nodes.values())
        elif cmd == (0x14, 0x00):
            body = b"".join(
                field(1, field(2, "00:00:5E:00:53:01") + field(4, node.serial))
                for node in self.nodes.values()
                for _ in range(node.clients)
            )
            body += b"".join(self.extra_hosts)
        return status.to_bytes(4, "little", signed=True) + body
