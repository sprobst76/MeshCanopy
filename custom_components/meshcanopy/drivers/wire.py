"""Wire format of the local Tenda protocol: frames on TCP 9000 and protobuf fields.

Standard library only and without relative imports, so that it can also be loaded by path.

Everything received is untrusted. Malformed input raises `WireError`, whose messages never
contain received bytes.

Protobuf encoding: https://protobuf.dev/programming-guides/encoding/
"""

from collections.abc import Iterator
from enum import IntEnum
import socket
import time
from typing import NamedTuple

HEADER_SIZE = 16
MAX_PAYLOAD = 0xFFFF  # The frame header has a 16-bit length.
STATUS_SIZE = 4

_MAGIC = b"\x24\x00"
_REQUEST = 0x07
_RESPONSE = 0x06
_MARKER = b"\x00\xd5"
_REQUEST_TRAILER = b"\x00\x00\x01\x00\x00\x00"

_MAX_VARINT_BYTES = 10
_MAX_UINT32 = (1 << 32) - 1
_MAX_UINT64 = (1 << 64) - 1


class WireError(Exception):
    """The data does not follow the wire format."""


class WireType(IntEnum):
    """Supported protobuf wire types; the deprecated groups (3, 4) are not."""

    VARINT = 0
    I64 = 1
    LEN = 2
    I32 = 5


class Field(NamedTuple):
    """One protobuf field.

    `value` is bytes for LEN and an unsigned int for all other wire types.
    """

    number: int
    wire_type: WireType
    value: int | bytes


def read_varint(data: bytes, offset: int = 0) -> tuple[int, int]:
    """Decode the varint at `offset`; return its unsigned value and the offset after it."""
    if offset < 0:
        raise ValueError("offset must not be negative")
    value = 0
    for index, byte in enumerate(data[offset : offset + _MAX_VARINT_BYTES]):
        value |= (byte & 0x7F) << (7 * index)
        if byte < 0x80:
            if value > _MAX_UINT64:
                raise WireError("varint exceeds 64 bits")
            return value, offset + index + 1
    if len(data) - offset >= _MAX_VARINT_BYTES:
        raise WireError("varint is too long")
    raise WireError("truncated varint")


def to_int32(value: int) -> int:
    """Interpret a decoded varint as int32; like protobuf, use only the low 32 bits."""
    return _signed(value, 32)


def to_int64(value: int) -> int:
    """Interpret a decoded varint as int64."""
    return _signed(value, 64)


def _signed(value: int, bits: int) -> int:
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def iter_fields(data: bytes) -> Iterator[Field]:
    """Yield the fields of one protobuf message in order, without descending into LEN fields.

    Errors surface during iteration, possibly after some valid fields.
    """
    if len(data) > MAX_PAYLOAD:
        raise WireError("message is too large")
    offset = 0
    while offset < len(data):
        tag, offset = read_varint(data, offset)
        number = tag >> 3
        if tag > _MAX_UINT32 or number == 0:
            raise WireError("invalid field number")
        try:
            wire_type = WireType(tag & 0x07)
        except ValueError:
            raise WireError("unsupported wire type") from None

        if wire_type is WireType.VARINT:
            number_value, offset = read_varint(data, offset)
            yield Field(number, wire_type, number_value)
            continue

        if wire_type is WireType.LEN:
            size, offset = read_varint(data, offset)
        else:
            size = 8 if wire_type is WireType.I64 else 4
        if size > len(data) - offset:
            raise WireError("truncated field")
        raw = data[offset : offset + size]
        offset += size
        if wire_type is WireType.LEN:
            yield Field(number, wire_type, raw)
        else:
            yield Field(number, wire_type, int.from_bytes(raw, "little"))


def build_request(
    sequence: int, module: int, command: int, payload: bytes = b""
) -> bytes:
    """Build a complete request frame. Arguments out of range raise ValueError."""
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload is too large")
    return b"".join(
        (
            _MAGIC,
            bytes((_REQUEST, sequence)),
            _MARKER,
            len(payload).to_bytes(2, "big"),
            bytes((module, command)),
            _REQUEST_TRAILER,
            payload,
        )
    )


def parse_response_header(
    header: bytes, *, sequence: int, module: int, command: int
) -> int:
    """Check that `header` answers the given request; return the payload length.

    Bytes 10-15 are not checked, their meaning in responses is not specified.
    """
    if len(header) != HEADER_SIZE:
        raise WireError("wrong header size")
    if header[:2] != _MAGIC or header[4:6] != _MARKER:
        raise WireError("not a Tenda frame")
    if header[2] != _RESPONSE:
        raise WireError("frame is not a response")
    if header[3] != sequence:
        raise WireError("response has an unexpected sequence number")
    if (header[8], header[9]) != (module, command):
        raise WireError("response belongs to another command")
    return int.from_bytes(header[6:8], "big")


def split_status(payload: bytes) -> tuple[int, bytes]:
    """Split a response payload into its status (int32, little-endian) and the message."""
    if len(payload) < STATUS_SIZE:
        raise WireError("response has no status")
    status = int.from_bytes(payload[:STATUS_SIZE], "little", signed=True)
    return status, payload[STATUS_SIZE:]


def read_exact(sock: socket.socket, size: int, deadline: float) -> bytes:
    """Read exactly `size` bytes from a blocking socket before `deadline` (time.monotonic()).

    The deadline covers the whole call, so a peer sending single bytes cannot extend it.
    Changes the socket's timeout. Raises TimeoutError when the deadline passes and WireError
    when the peer closes early; other socket errors (OSError) pass through.
    """
    if not 0 <= size <= MAX_PAYLOAD:
        raise ValueError("size is out of range")
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("deadline exceeded")
        sock.settimeout(remaining)
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise WireError("connection closed early")
        data += chunk
    return bytes(data)
