"""Read-only driver for the local Tenda Nova protocol (TCP 9000), tested on the MW12.

Blocking, so Home Assistant must run it in an executor. Only the read commands
listed below exist here; nothing is ever written to the router.

Serial numbers are hashed while parsing and never leave this module. Exception
messages end up in logs, so they must not contain payload bytes or the token.

The protocol has no encryption and does not authenticate the router: whatever
answers at the configured address receives the token. So the address must be a
literal local one, and every response is treated as untrusted input.

Protocol facts: https://github.com/nedobylskiy/tenda-nova-cli (PROTOCOL.md) and
tests on an MW12 with firmware V1.0.0.44(13433). Framing and protobuf
decoding are in `wire.py`.
"""

from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
import re
import socket
import time

from .base import (
    MAX_NODES,
    MAX_TEXT,
    MeshAddressError,
    MeshAuthError,
    MeshClient,
    MeshConnectionError,
    MeshNode,
    MeshProtocolError,
    is_local_address,
)
from .wire import (
    HEADER_SIZE,
    WireError,
    WireType,
    build_request,
    iter_fields,
    parse_response_header,
    read_exact,
    split_status,
    to_int32,
)

PORT = 9000
# Seconds for connecting, sending or one response, and for one complete fetch.
TIMEOUT = 5
FETCH_TIMEOUT = 15

GET_STA = (0x18, 0x00)
LOGIN = (0x18, 0x01)
NODE_STATUS = (0x11, 0x00)
HOST_LIST = (0x14, 0x00)
READ_COMMANDS = frozenset({GET_STA, LOGIN, NODE_STATUS, HOST_LIST})

STATUS_DENIED = -1

TOKEN_RE = re.compile(r"[0-9a-fA-F]{32}")


def is_valid_token(token: str) -> bool:
    """Return whether the token has the expected format."""
    return TOKEN_RE.fullmatch(token) is not None


def login_payload(token: str) -> bytes:
    """Return the LOGIN message: field 1 is the token, field 2 an empty string."""
    return b"\x0a\x20" + token.encode("ascii") + b"\x12\x00"


def node_id(serial: bytes) -> str:
    """Derive a stable id from the serial number without containing it."""
    return hashlib.sha256(b"meshcanopy:tenda_nova:" + serial).hexdigest()[:16]


class _Message:
    """The known fields of one protobuf message.

    As in proto3, a missing field equals zero or empty. Fields with an unexpected
    wire type count as missing.
    """

    def __init__(self, data: bytes) -> None:
        self._numbers: dict[int, int] = {}
        self._blobs: dict[int, list[bytes]] = {}
        for field in iter_fields(data):
            if field.wire_type is WireType.VARINT:
                self._numbers[field.number] = to_int32(field.value)
            elif field.wire_type is WireType.LEN:
                self._blobs.setdefault(field.number, []).append(field.value)

    def number(self, number: int) -> int:
        return self._numbers.get(number, 0)

    def blob(self, number: int) -> bytes:
        return self._blobs.get(number, [b""])[-1]

    def text(self, number: int) -> str | None:
        return _clean(self.blob(number))

    def messages(self, number: int) -> list["_Message"]:
        return [_Message(blob) for blob in self._blobs.get(number, [])]


def _printable(raw: bytes) -> str:
    """Decode a string without control and formatting characters."""
    return "".join(c for c in raw.decode("utf-8", "replace") if c.isprintable())


def _clean(raw: bytes) -> str | None:
    """Decode a string from the router for logs, terminals and the UI.

    Control and formatting characters are dropped and the length is limited.
    """
    return _printable(raw).strip()[:MAX_TEXT] or None


def _name(message: _Message, number: int, serials: set[str]) -> str | None:
    """Return a node or client name, unless it gives away a node serial number."""
    # Search the whole string: the length limit could cut a serial in half.
    full = _printable(message.blob(number)).casefold()
    if any(serial in full for serial in serials):
        return None
    return message.text(number)


def _rssi(value: int) -> int | None:
    """Return an RSSI in dBm.

    The router can report zero. Its meaning is unconfirmed, so it does not count as
    a signal strength.
    """
    return value if -128 <= value < 0 else None


def _clients(
    nodes: list[_Message], hosts: list[_Message], serials: set[str]
) -> tuple[dict[bytes, list[MeshClient]], Counter[bytes]]:
    """Return the client entries and the number of wired ones per node serial.

    The router also lists mesh nodes as clients of other nodes; those are skipped.
    Host fields: 1 IP, 2 MAC, 3 connection (0 or omitted wired, 1 2.4 GHz,
    2 5 GHz), 4 node serial, 9 RSSI, 10 host name.
    """
    node_ips = {ip for node in nodes if (ip := node.text(8))}
    node_macs = {mac.lower() for node in nodes if (mac := node.text(9))}

    clients: defaultdict[bytes, list[MeshClient]] = defaultdict(list)
    wired: Counter[bytes] = Counter()
    for host in hosts:
        if host.text(1) in node_ips or (host.text(2) or "").lower() in node_macs:
            continue
        serial = host.blob(4)
        connection = host.number(3)
        band = {1: "2.4", 2: "5"}.get(connection)
        if connection == 0:
            wired[serial] += 1
        clients[serial].append(
            MeshClient(
                name=_name(host, 10, serials),
                ip=host.text(1),
                band=band,
                signal=_rssi(host.number(9)) if band else None,
            )
        )
    return clients, wired


def _signals(node: _Message) -> dict[str, int | None]:
    signals = {
        node_id(serial): _rssi(neighbor.number(3))
        for neighbor in node.messages(13)
        if (serial := neighbor.blob(1))
    }
    if len(signals) > MAX_NODES:
        raise MeshProtocolError("router returned too many neighbors")
    return signals


def parse_nodes(node_body: bytes, host_body: bytes) -> dict[str, MeshNode]:
    """Combine a NodeStatus and a HostList message into nodes keyed by node id."""
    with _wire_errors():
        records = _Message(node_body).messages(1)
        if len(records) > MAX_NODES:
            raise MeshProtocolError("router returned too many nodes")
        serials = {
            serial.casefold()
            for record in records
            if (serial := _clean(record.blob(1)))
        }
        hosts = _Message(host_body).messages(1)
        clients, wired = _clients(records, hosts, serials)
        nodes: dict[str, MeshNode] = {}
        for record in records:
            serial = record.blob(1)
            if not serial:
                continue
            # Unnamed nodes may report a name that contains their serial number.
            name = _name(record, 4, serials)
            own = tuple(clients.get(serial, ()))
            node = MeshNode(
                id=node_id(serial),
                online=record.number(3) == 1,
                is_main=record.number(2) == 1,
                name=name,
                model=record.text(6),
                firmware=record.text(7),
                ip=record.text(8),
                clients=len(own),
                clients_wifi=sum(client.band is not None for client in own),
                clients_wired=wired[serial],
                signals_5ghz=_signals(record),
                client_list=own,
            )
            nodes[node.id] = node
    if not nodes:
        # The answering router is a node itself, so this is never a valid state.
        raise MeshProtocolError("router returned an empty node list")
    return nodes


@contextmanager
def _wire_errors() -> Iterator[None]:
    try:
        yield
    except WireError as err:
        raise MeshProtocolError(f"invalid response: {err}") from err


@contextmanager
def _connect(host: str) -> Iterator["_Session"]:
    """Open a connection and translate all its errors to MeshError."""
    if not is_local_address(host):
        raise MeshAddressError("host is not a local IP address")
    deadline = time.monotonic() + FETCH_TIMEOUT
    try:
        with (
            _wire_errors(),
            socket.create_connection((host, PORT), timeout=TIMEOUT) as sock,
        ):
            yield _Session(sock, deadline)
    except OSError as err:
        raise MeshConnectionError(
            f"connection failed: {err.strerror or type(err).__name__}"
        ) from err


class _Session:
    """Consecutively numbered requests on one connection."""

    def __init__(self, sock: socket.socket, deadline: float) -> None:
        self._sock = sock
        self._deadline = deadline
        self._sequence = 0x80

    def request(
        self, command: tuple[int, int], payload: bytes = b""
    ) -> tuple[int, bytes]:
        """Send one request and return the status and the message of the response."""
        # The token would also permit write commands; never send one.
        if command not in READ_COMMANDS:
            raise ValueError("only read commands are allowed")
        sequence = self._sequence
        self._sequence += 1

        deadline = min(self._deadline, time.monotonic() + TIMEOUT)
        self._sock.settimeout(TIMEOUT)
        self._sock.sendall(build_request(sequence, *command, payload))
        header = read_exact(self._sock, HEADER_SIZE, deadline)
        size = parse_response_header(
            header, sequence=sequence, module=command[0], command=command[1]
        )
        return split_status(read_exact(self._sock, size, deadline))

    def read(self, command: tuple[int, int]) -> bytes:
        """Return the message of a command that must succeed."""
        status, message = self.request(command)
        if status != 0:
            raise MeshProtocolError(
                f"command {command[0]:02x}/{command[1]:02x} returned status {status}"
            )
        return message


def hello(host: str) -> int:
    """Send the handshake that needs no token and return its status."""
    with _connect(host) as session:
        status, _ = session.request(GET_STA)
    return status


class TendaNovaDriver:
    """Reads the mesh state, using one short-lived connection per call."""

    manufacturer = "Tenda"

    def __init__(self, host: str, token: str) -> None:
        """Initialize the driver."""
        if not is_valid_token(token):
            raise ValueError("token must be 32 hex characters")
        self._host = host
        self._token = token

    def fetch(self) -> dict[str, MeshNode]:
        """Log in and return all mesh nodes keyed by node id."""
        with _connect(self._host) as session:
            session.request(GET_STA)
            status, _ = session.request(LOGIN, login_payload(self._token))
            if status == STATUS_DENIED:
                raise MeshAuthError("router rejected the login token")
            if status != 0:
                raise MeshProtocolError(f"login returned status {status}")
            node_body = session.read(NODE_STATUS)
            host_body = session.read(HOST_LIST)
        return parse_nodes(node_body, host_body)
