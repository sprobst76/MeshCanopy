"""Tests for the wire format. Protobuf examples: https://protobuf.dev/programming-guides/encoding/"""

from collections.abc import Iterator
import importlib.util
import random
import socket
import threading
import time

from fake_router import varint
import pytest

from custom_components.meshcanopy.drivers import wire
from custom_components.meshcanopy.drivers.wire import Field, WireError, WireType

MINUS_TWO = bytes.fromhex("feffffffffffffffff01")
HEADER = bytes.fromhex("2400062a00d501021100000000000000")
REQUEST = {"sequence": 0x2A, "module": 0x11, "command": 0x00}


@pytest.fixture
def pair() -> Iterator[tuple[socket.socket, socket.socket]]:
    """Two connected sockets."""
    left, right = socket.socketpair()
    with left, right:
        yield left, right


@pytest.mark.parametrize(
    ("data", "value"),
    [
        (b"\x00", 0),
        (b"\x01", 1),
        (b"\x96\x01", 150),
        (b"\x80\x00", 0),
        (MINUS_TWO, 2**64 - 2),
        (b"\xff" * 9 + b"\x01", 2**64 - 1),
    ],
)
def test_varint(data: bytes, value: int) -> None:
    """Valid varints, also in the middle of other data."""
    assert wire.read_varint(data) == (value, len(data))
    assert wire.read_varint(b"\xff" + data + b"\xff", 1) == (value, len(data) + 1)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "truncated"),
        (b"\x96", "truncated"),
        (b"\xff" * 9, "truncated"),
        (b"\xff" * 10, "too long"),
        (b"\x80" * 10 + b"\x01", "too long"),
        (b"\xff" * 9 + b"\x02", "64 bits"),
    ],
)
def test_varint_malformed(data: bytes, message: str) -> None:
    """Truncated, overlong and overflowing varints."""
    with pytest.raises(WireError, match=message):
        wire.read_varint(data)


def test_varint_offsets() -> None:
    """An offset past the end is truncated input, a negative one a caller bug."""
    with pytest.raises(WireError):
        wire.read_varint(b"\x01", 5)
    with pytest.raises(ValueError):
        wire.read_varint(b"\x01", -1)


def test_signed() -> None:
    """Two's complement interpretation."""
    value, _ = wire.read_varint(MINUS_TWO)
    assert wire.to_int32(value) == wire.to_int64(value) == -2
    assert wire.to_int32(150) == wire.to_int64(150) == 150
    assert wire.to_int32(2**31 - 1) == 2**31 - 1
    assert wire.to_int32(2**31) == -(2**31)
    assert wire.to_int64(2**31) == 2**31
    assert wire.to_int64(2**63) == -(2**63)


@pytest.mark.parametrize(
    ("data", "fields"),
    [
        ("", []),
        ("089601", [Field(1, WireType.VARINT, 150)]),
        ("120774657374696e67", [Field(2, WireType.LEN, b"testing")]),
        ("1a03089601", [Field(3, WireType.LEN, b"\x08\x96\x01")]),
        (
            "220568656c6c6f2a03010203",
            [Field(4, WireType.LEN, b"hello"), Field(5, WireType.LEN, b"\x01\x02\x03")],
        ),
        ("1200", [Field(2, WireType.LEN, b"")]),
        ("09c800000000000000", [Field(1, WireType.I64, 200)]),
        ("0dc8000000", [Field(1, WireType.I32, 200)]),
        ("f8ffffff0f01", [Field(2**29 - 1, WireType.VARINT, 1)]),
    ],
)
def test_fields(data: str, fields: list[Field]) -> None:
    """Examples from the specification and edge cases."""
    assert list(wire.iter_fields(bytes.fromhex(data))) == fields


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ("08", "truncated varint"),
        ("12", "truncated varint"),
        ("1207746573", "truncated field"),
        ("12ffffffffffffffffff01", "truncated field"),
        ("0900000000000000", "truncated field"),
        ("0d000000", "truncated field"),
        ("0b", "unsupported wire type"),
        ("0c", "unsupported wire type"),
        ("0e", "unsupported wire type"),
        ("0f", "unsupported wire type"),
        ("0001", "invalid field number"),
        ("808080801001", "invalid field number"),
    ],
)
def test_fields_malformed(data: str, message: str) -> None:
    """Malformed messages are rejected."""
    with pytest.raises(WireError, match=message):
        list(wire.iter_fields(bytes.fromhex(data)))


def test_fields_size_limit() -> None:
    """A message cannot be larger than a frame."""
    with pytest.raises(WireError, match="too large"):
        list(wire.iter_fields(bytes(wire.MAX_PAYLOAD + 1)))


def test_fields_random_input() -> None:
    """Arbitrary input ends normally or with WireError."""
    rng = random.Random(1)
    for _ in range(5000):
        data = varint(rng.randrange(1, 64) << 3 | rng.randrange(8)) + rng.randbytes(
            rng.randrange(40)
        )
        try:
            fields = list(wire.iter_fields(data))
        except WireError:
            continue
        assert len(fields) <= len(data)


def test_build_request() -> None:
    """The header follows the protocol description."""
    assert wire.build_request(0x2A, 0x18, 0x01, b"abc") == (
        bytes.fromhex("2400072a00d500031801000001000000") + b"abc"
    )
    assert wire.build_request(0, 0x11, 0)[6:8] == b"\x00\x00"
    assert wire.build_request(0, 0x11, 0, bytes(wire.MAX_PAYLOAD))[6:8] == b"\xff\xff"


@pytest.mark.parametrize(
    "args",
    [(256, 0, 0), (-1, 0, 0), (0, 256, 0), (0, 0, 256), (0, 0, 0, bytes(0x10000))],
)
def test_build_request_out_of_range(args: tuple) -> None:
    """Values that do not fit the header are caller bugs."""
    with pytest.raises(ValueError):
        wire.build_request(*args)


def test_response_header() -> None:
    """A matching header yields the big-endian payload length."""
    assert wire.parse_response_header(HEADER, **REQUEST) == 0x0102


@pytest.mark.parametrize(
    ("position", "message"),
    [
        (0, "not a Tenda frame"),
        (1, "not a Tenda frame"),
        (2, "not a response"),
        (3, "sequence"),
        (4, "not a Tenda frame"),
        (5, "not a Tenda frame"),
        (8, "another command"),
        (9, "another command"),
    ],
)
def test_response_header_mismatch(position: int, message: str) -> None:
    """Every checked byte matters, and messages do not repeat received data."""
    header = bytearray(HEADER)
    header[position] = 0xEE
    with pytest.raises(WireError, match=message) as error:
        wire.parse_response_header(bytes(header), **REQUEST)
    assert not any(text in str(error.value).lower() for text in ("ee", "238"))


@pytest.mark.parametrize("header", [b"", HEADER[:-1], HEADER + b"\x00"])
def test_response_header_size(header: bytes) -> None:
    """The header has exactly 16 bytes."""
    with pytest.raises(WireError, match="header size"):
        wire.parse_response_header(header, **REQUEST)


def test_split_status() -> None:
    """The status is a signed little-endian prefix."""
    assert wire.split_status(bytes(4) + b"\x08\x01") == (0, b"\x08\x01")
    assert wire.split_status(b"\xff" * 4) == (-1, b"")
    assert wire.split_status(b"\x01\x00\x00\x00") == (1, b"")
    with pytest.raises(WireError, match="status"):
        wire.split_status(bytes(3))


def test_read_exact(pair: tuple[socket.socket, socket.socket]) -> None:
    """Joins chunks and leaves the rest in the socket."""
    left, right = pair
    right.sendall(b"abc")
    timer = threading.Timer(0.05, right.sendall, (b"defg",))
    timer.start()
    deadline = time.monotonic() + 5
    assert wire.read_exact(left, 5, deadline) == b"abcde"
    timer.join()
    assert wire.read_exact(left, 0, deadline) == b""
    assert wire.read_exact(left, 2, deadline) == b"fg"


def test_read_exact_closed(pair: tuple[socket.socket, socket.socket]) -> None:
    """A connection closed early is an error."""
    left, right = pair
    right.sendall(b"abc")
    right.close()
    with pytest.raises(WireError, match="closed early"):
        wire.read_exact(left, 4, time.monotonic() + 5)


def test_read_exact_deadline(pair: tuple[socket.socket, socket.socket]) -> None:
    """Trickled bytes do not extend the deadline."""
    left, right = pair
    stop = threading.Event()

    def trickle() -> None:
        while not stop.wait(0.02):
            right.sendall(b"x")

    thread = threading.Thread(target=trickle)
    thread.start()
    start = time.monotonic()
    try:
        with pytest.raises(TimeoutError):
            wire.read_exact(left, 1000, start + 0.2)
        assert time.monotonic() - start < 2
    finally:
        stop.set()
        thread.join()


@pytest.mark.parametrize("size", [-1, wire.MAX_PAYLOAD + 1])
def test_read_exact_size(pair: tuple[socket.socket, socket.socket], size: int) -> None:
    """Sizes outside a frame are caller bugs."""
    with pytest.raises(ValueError):
        wire.read_exact(pair[0], size, time.monotonic() + 1)


def test_load_by_path() -> None:
    """The module works without its package, as the CLI script needs it."""
    spec = importlib.util.spec_from_file_location("standalone_wire", wire.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert next(module.iter_fields(b"\x08\x96\x01")).value == 150
