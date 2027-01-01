"""What every mesh driver has in common: errors, node data, limits and the address check."""

from dataclasses import dataclass, field
import ipaddress
from typing import Protocol

# Far above any real mesh. Every node becomes a device in Home Assistant, so a
# bogus response must not be able to create thousands of them.
MAX_NODES = 32
# Characters per name, model and so on.
MAX_TEXT = 64

# Listed explicitly: ipaddress' is_private also covers ranges that are not LANs.
LOCAL_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "127.0.0.0/8",
        "fc00::/7",
        "fe80::/10",
        "::1/128",
    )
)


class MeshError(Exception):
    """Base class for all driver errors.

    Messages end up in logs, so they must not contain received bytes or credentials.
    """


class MeshAddressError(MeshError):
    """The configured address is not a literal local IP address."""


class MeshConnectionError(MeshError):
    """The router could not be reached or stopped answering."""


class MeshAuthError(MeshError):
    """The router rejected the credentials."""


class MeshProtocolError(MeshError):
    """The router sent something the driver does not understand."""


@dataclass(frozen=True, slots=True)
class MeshClient:
    """One client entry of the router.

    Name and address identify people, so they stay out of `repr` and with it out
    of logs and error messages.
    """

    name: str | None = field(repr=False)
    ip: str | None = field(repr=False)
    # "2.4" or "5" for Wi-Fi, None if wired or unknown.
    band: str | None
    # RSSI in dBm, None without a usable reading.
    signal: int | None


@dataclass(frozen=True, slots=True)
class MeshNode:
    """State of one mesh node. Offline nodes may report empty fields (None here)."""

    # Stable, and must not reveal the serial number.
    id: str
    online: bool
    is_main: bool
    name: str | None
    model: str | None
    firmware: str | None
    ip: str | None
    # Client entries of the router, without the mesh nodes themselves. The list
    # can still contain devices that are no longer reachable.
    clients: int
    clients_wifi: int
    clients_wired: int
    # Neighbor node id -> RSSI in dBm, None if there is no usable reading.
    signals_5ghz: dict[str, int | None]
    # The entries counted in `clients`.
    client_list: tuple[MeshClient, ...] = ()


class MeshDriver(Protocol):
    """Reads the state of one mesh."""

    manufacturer: str

    def fetch(self) -> dict[str, MeshNode]:
        """Return all nodes keyed by node id. Blocking; raises only MeshError."""


def is_local_address(host: str) -> bool:
    """Return whether the host is a literal IP address of a local network.

    Names are refused because whoever controls their resolution would decide
    where the credentials are sent.
    """
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(address in network for network in LOCAL_NETWORKS)
