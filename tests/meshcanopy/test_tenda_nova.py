"""Tests for the Tenda Nova driver."""

from __future__ import annotations

import contextlib
import random
import socket
import threading
import time
from unittest.mock import Mock, patch

from fake_router import (
    BAD_TOKEN,
    GOOD_TOKEN,
    READ_COMMANDS,
    FakeNode,
    FakeRouter,
    field,
    host,
)
import pytest

from custom_components.meshcanopy.drivers import base
from custom_components.meshcanopy.drivers import tenda_nova as tenda
from custom_components.meshcanopy.drivers.tenda_nova import TendaNovaDriver, node_id

HOST = "127.0.0.1"


def test_fetch_parses_nodes_and_sends_only_read_commands(router: FakeRouter) -> None:
    nodes = TendaNovaDriver(HOST, GOOD_TOKEN).fetch()

    main = nodes[node_id(b"SECRET-MAIN")]
    assert (main.name, main.ip, main.model) == ("Nord", "192.0.2.1", "MW12v1")
    assert main.firmware == "V1.0.0.44(13433)"
    assert main.is_main and main.online
    assert main.clients == 3
    # Zero is not a signal strength, negative values are decoded from 64 bit.
    assert main.signals_5ghz == {
        node_id(b"SECRET-SOUTH"): None,
        node_id(b"SECRET-WEST"): -50,
    }
    assert nodes[node_id(b"SECRET-SOUTH")].name == "Süd"
    assert "SECRET" not in repr(nodes)
    assert set(router.commands) == READ_COMMANDS


def test_offline_node_has_empty_values(router: FakeRouter) -> None:
    router.nodes["west"].online = False
    node = TendaNovaDriver(HOST, GOOD_TOKEN).fetch()[node_id(b"SECRET-WEST")]
    assert not node.online
    assert (node.name, node.ip, node.firmware, node.model) == (None,) * 4


def test_node_named_after_its_serial_gets_no_name() -> None:
    body = field(1, field(1, "SECRET") + field(3, 1) + field(4, "Nova_SECRET"))
    assert tenda.parse_nodes(body, b"")[node_id(b"SECRET")].name is None


@pytest.mark.parametrize(
    "name",
    ["SECRET-A", "cam_secret-b", "Nova_SECRET-\nB", "x" * 60 + "SECRET-A"],
)
def test_client_named_after_a_node_serial_gets_no_name(name: str) -> None:
    body = field(1, field(1, "SECRET-A")) + field(1, field(1, "SECRET-B"))
    nodes = tenda.parse_nodes(body, host("SECRET-A", 1, name=name))
    assert nodes[node_id(b"SECRET-A")].client_list[0].name is None


def test_rejected_token(router: FakeRouter) -> None:
    with pytest.raises(base.MeshAuthError) as info:
        TendaNovaDriver(HOST, BAD_TOKEN).fetch()
    assert BAD_TOKEN not in str(info.value)


def test_other_login_status_is_not_an_auth_error(router: FakeRouter) -> None:
    router.login_status = 18
    with pytest.raises(base.MeshProtocolError, match="status 18"):
        TendaNovaDriver(HOST, BAD_TOKEN).fetch()


def test_empty_node_list_is_an_error(router: FakeRouter) -> None:
    router.nodes = {}
    with pytest.raises(base.MeshProtocolError, match="empty node list"):
        TendaNovaDriver(HOST, GOOD_TOKEN).fetch()


def test_connection_refused(socket_enabled: None) -> None:
    with (
        patch.object(tenda, "PORT", 1),
        pytest.raises(base.MeshConnectionError, match="refused"),
    ):
        TendaNovaDriver(HOST, GOOD_TOKEN).fetch()


def test_silent_router_times_out(socket_enabled: None) -> None:
    with (
        socket.create_server((HOST, 0)) as server,
        patch.object(tenda, "PORT", server.getsockname()[1]),
        patch.object(tenda, "TIMEOUT", 0.2),
        pytest.raises(base.MeshConnectionError, match="[Tt]ime"),
    ):
        TendaNovaDriver(HOST, GOOD_TOKEN).fetch()


@pytest.mark.parametrize(
    "host",
    ["192.168.1.1", "10.0.0.1", "172.31.0.1", "169.254.1.1", "fe80::1%eth0", "fd00::1"],
)
def test_local_addresses_are_accepted(host: str) -> None:
    assert tenda.is_local_address(host)


@pytest.mark.parametrize(
    "host",
    [
        "",
        "router.lan",
        "localhost",
        "8.8.8.8",
        "172.32.0.1",
        "192.0.2.1",
        "0.0.0.0",
        "::ffff:8.8.8.8",
        "2001:4860:4860::8888",
        "192.168.1.1:9000",
        "3232235777",
    ],
)
def test_token_never_leaves_the_local_network(host: str) -> None:
    with (
        patch.object(tenda.socket, "create_connection") as connect,
        pytest.raises(base.MeshAddressError),
    ):
        TendaNovaDriver(host, GOOD_TOKEN).fetch()
    connect.assert_not_called()


def test_dripping_router_hits_the_total_timeout(socket_enabled: None) -> None:
    def drip(server: socket.socket) -> None:
        connection, _ = server.accept()
        with connection, contextlib.suppress(OSError):
            # Announce 65535 bytes, then keep the socket busy with single ones.
            connection.sendall(b"\x24\x00\x06\x80\x00\xd5\xff\xff\x18\x00" + bytes(6))
            while True:
                connection.sendall(b"\x00")
                time.sleep(0.02)

    with socket.create_server((HOST, 0)) as server:
        thread = threading.Thread(target=drip, args=(server,))
        thread.start()
        start = time.monotonic()
        with (
            patch.object(tenda, "PORT", server.getsockname()[1]),
            patch.object(tenda, "FETCH_TIMEOUT", 0.3),
            pytest.raises(base.MeshConnectionError, match="[Tt]ime"),
        ):
            TendaNovaDriver(HOST, GOOD_TOKEN).fetch()
        assert time.monotonic() - start < 2
        thread.join(timeout=5)


def test_other_commands_are_never_sent() -> None:
    sock = Mock()
    session = tenda._Session(sock, time.monotonic() + 5)
    with pytest.raises(ValueError, match="read commands"):
        session.request((0x11, 0x01))
    sock.sendall.assert_not_called()


def test_router_strings_are_cleaned_and_limited() -> None:
    name = "\x1b[31mWe\nst\u202e" + "x" * 500
    body = field(1, field(1, "SECRET") + field(4, name) + field(7, "V1\r\n"))
    node = tenda.parse_nodes(body, b"")[node_id(b"SECRET")]
    assert node.name == ("[31mWest" + "x" * 500)[: tenda.MAX_TEXT]
    assert node.firmware == "V1"


def test_excessive_nodes_and_neighbors_are_refused() -> None:
    nodes = b"".join(field(1, field(1, f"S{n}")) for n in range(tenda.MAX_NODES + 1))
    with pytest.raises(base.MeshProtocolError, match="too many nodes"):
        tenda.parse_nodes(nodes, b"")
    neighbors = b"".join(
        field(13, field(1, f"S{n}")) for n in range(tenda.MAX_NODES + 1)
    )
    with pytest.raises(base.MeshProtocolError, match="too many neighbors"):
        tenda.parse_nodes(field(1, field(1, "S") + neighbors), b"")


def test_mutated_responses_raise_only_client_errors() -> None:
    rng = random.Random(1)
    valid = FakeNode("S", "Name", "192.0.2.1", signals={"T": -60}).encode()
    for _ in range(20000):
        data = bytearray(valid)
        for _ in range(rng.randint(1, 6)):
            data[rng.randrange(len(data))] = rng.randrange(256)
        body = bytes(data)
        with contextlib.suppress(base.MeshError):
            tenda.parse_nodes(body, body)


@pytest.mark.parametrize("token", ["", "ab", "zz" * 16, GOOD_TOKEN + "\n", "é" * 32])
def test_malformed_token_is_refused_locally(token: str) -> None:
    with pytest.raises(ValueError, match="32 hex"):
        TendaNovaDriver(HOST, token)


@pytest.mark.parametrize(
    "body", [b"\x0a\x05ab", b"\x0a\x80", b"\x0b", field(1, b"\x0a\x05x")]
)
def test_garbage_raises_protocol_error(body: bytes) -> None:
    with pytest.raises(base.MeshProtocolError):
        tenda.parse_nodes(body, b"")


def test_fields_with_an_unexpected_wire_type_count_as_missing() -> None:
    """A number in place of a name, and a string in place of the online flag."""
    body = field(1, field(1, "SECRET") + field(3, "1") + field(4, 5))
    node = tenda.parse_nodes(body, b"")[node_id(b"SECRET")]
    assert node.name is None
    assert not node.online


@pytest.mark.parametrize(
    "response",
    [
        b"HTTP/1.1 400 Bad Request\r\n\r\n",
        b"\x24\x00\x06\x80\x00\xd5\x00\x00\x18\x00" + bytes(6),  # No status.
        b"\x24\x00\x06\x80",  # Closed within the header.
        b"",
    ],
)
def test_unusable_answer_raises_protocol_error(
    socket_enabled: None, response: bytes
) -> None:
    """Another kind of service on the port is not a connection problem."""

    def answer(server: socket.socket) -> None:
        connection, _ = server.accept()
        with connection:
            connection.recv(100)
            connection.sendall(response)

    with socket.create_server((HOST, 0)) as server:
        thread = threading.Thread(target=answer, args=(server,))
        thread.start()
        with (
            patch.object(tenda, "PORT", server.getsockname()[1]),
            pytest.raises(base.MeshProtocolError, match="invalid response"),
        ):
            TendaNovaDriver(HOST, GOOD_TOKEN).fetch()
        thread.join(timeout=5)


def test_hello_needs_no_token(router: FakeRouter) -> None:
    assert tenda.hello(HOST) == 0
    assert router.commands == [tenda.GET_STA]


def test_client_counts_skip_mesh_nodes_and_split_by_connection(
    router: FakeRouter,
) -> None:
    """Nodes listed as hosts are not clients; Wi-Fi and wired are counted apart."""
    main = router.nodes["main"]
    router.extra_hosts = [
        # The main node showing up as a wired client of the west node.
        field(1, field(1, main.ip) + field(4, "SECRET-WEST")),
        field(1, field(1, "192.0.2.50") + field(3, 2) + field(4, "SECRET-WEST")),
        field(1, field(1, "192.0.2.51") + field(3, 1) + field(4, "SECRET-WEST")),
        field(1, field(1, "192.0.2.52") + field(4, "SECRET-WEST")),
    ]
    nodes = {
        node.name: node for node in TendaNovaDriver(HOST, GOOD_TOKEN).fetch().values()
    }
    west = nodes["West"]
    assert (west.clients, west.clients_wifi, west.clients_wired) == (3, 2, 1)


def test_client_list_has_band_signal_and_hides_name_and_address() -> None:
    body = field(1, field(1, "SECRET") + field(3, 1) + field(8, "192.0.2.1"))
    hosts = (
        host("SECRET", 1, -74, "Phone-A", "192.0.2.50"),
        host("SECRET", 2, -75, "Tablet\x1b\n-B"),
        host("SECRET", 2, 0),
        host("SECRET", 1, 12),
        host("SECRET", 1),
        host("SECRET", 0, -60, "Printer"),
        host("SECRET", 7, -60),
        # The node itself is not a client.
        host("SECRET", 1, -90, ip="192.0.2.1"),
    )
    node = tenda.parse_nodes(body, b"".join(hosts))[node_id(b"SECRET")]

    assert [(client.band, client.signal) for client in node.client_list] == [
        ("2.4", -74),
        ("5", -75),
        ("5", None),
        ("2.4", None),
        ("2.4", None),
        (None, None),
        (None, None),
    ]
    assert (node.clients, node.clients_wifi, node.clients_wired) == (7, 5, 1)
    assert [client.name for client in node.client_list[:3]] == [
        "Phone-A",
        "Tablet-B",
        None,
    ]
    assert node.client_list[0].ip == "192.0.2.50"
    for private in ("Phone", "Tablet", "Printer", "192.0.2.50"):
        assert private not in repr(node)
