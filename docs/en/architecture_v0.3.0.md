# Architecture of MeshCanopy (v0.3.0, 2027-01-01)

English | [Deutsch](../de/architecture_v0.3.0.md)

Applies to MeshCanopy 0.3.0, domain `meshcanopy`.

## Overview

```
Home Assistant
  config_flow ──┐
  coordinator ──┼─► drivers/tenda_nova.py ──TCP 9000──► main node (<IP>) ──► mesh
       │        │        (blocking, runs in the executor)
       ├─ device registry (one device per node)
       └─ binary_sensor / sensor (via entity.py)

tools/tenda_probe.py ──► the same driver, without Home Assistant
```

Only the main node is polled. It reports the state of all nodes.

## Modules (`custom_components/meshcanopy/`)

| File | Task |
|---|---|
| `drivers/base.py` | Shared by all drivers: errors, `MeshNode` data class, `MeshDriver` protocol, limits, address check |
| `drivers/tenda_nova.py` | Tenda Nova: login, queries, parsing. Read commands only |
| `drivers/wire.py` | Wire format: frames and Protobuf fields |
| `coordinator.py` | Poll every 60 s, error translation, device registry upkeep, limit of 32 devices |
| `config_flow.py` | Setup (IP, token), reauthentication and reconfiguration |
| `entity.py` | Base class; also creates entities for nodes that appear later |
| `sensor.py` | Clients, IP, firmware (disabled by default), 5 GHz signal per neighbor |
| `binary_sensor.py` | Online state |
| `diagnostics.py` | Diagnostics download as an allow list |
| `const.py`, `__init__.py` | Constants, loading and unloading |

`drivers/` uses only the Python standard library and runs with Python 3.12 or later.

## One poll

1. New TCP connection, `GET_STA`, `LOGIN` with the token.
2. Read `NodeStatus` and `HostList`, close the connection.
3. `parse_nodes` combines both; clients are the HostList entries per node without mesh nodes, split into Wi-Fi
   and wired.
4. The coordinator updates devices and entities.

## Error handling

| Driver error | During operation | In the setup dialogs |
|---|---|---|
| `MeshAuthError` (status -1) | Reauthentication is requested | `invalid_auth` |
| `MeshConnectionError` | Update failed, entities unavailable | `cannot_connect` |
| `MeshProtocolError` | Update failed, entities unavailable | `unsupported_response` |
| `MeshAddressError` | Update failed, entities unavailable | `invalid_host` |

Protocol errors include a response without a status, a response for another command and a connection closed
early.

## Decisions

| Decision | Reason |
|---|---|
| Own integration | The existing MW6 integrations do not query the node status |
| Read-only | No risk for the network |
| Driver modules, but no driver selection | Only one driver exists. A selection would be untested code |
| Node id = shortened hash of the serial number | Stable, and the serial number does not appear in plain text. A hash is not secrecy, see [hardening](hardening_v1.1.md) |
| RSSI 0 = "Unknown" | Meaning unconfirmed |
| No client entities | Out of scope, and personal data |
| Firmware sensor disabled | The device page shows the firmware anyway |
| Literal local IP addresses only | The token is sent unencrypted to this address, see [hardening](hardening_v1.1.md) |
| Short-lived connection per poll | No session handling needed |
| Diagnostics as an allow list | The file is meant for public issues; new fields must not appear there by accident |

## Tests

`uv run pytest` (Home Assistant test core 2026.10.4, simulated router). This also covers the command line tool,
which is started in a process without Home Assistant.

## Sources

- Source code in this repo
- <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md)
- <https://protobuf.dev/programming-guides/encoding/>
- <https://developers.home-assistant.io/docs/creating_integration_file_structure/>
