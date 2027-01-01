# Protocol TCP 9000 (v1.4, 2027-01-01)

Plaintext TCP on the LAN, Protobuf as payload. "Observed" refers to an MW12 with firmware V1.0.0.44(13433)
unless noted otherwise. **Observed:** Only the main node answers on the port.

## Frame (16-byte header)

```
24 00 | 07 request / 06 response | seq | 00 d5 | length (2, big-endian) |
module | command | 00 00 | 01 00 00 00 (client) | payload
```

The payload of a response starts with a status (4 bytes, int32, little-endian), then the Protobuf message.

Match responses by `seq`. **Documented:** Errors can come back under a different command. The driver treats
such a response, and one without a status, as a protocol error.

## Commands used (observed)

| Command | Name | Login needed |
|---|---|---|
| `18 00` | GET_STA | no |
| `18 01` | LOGIN, payload `0a 20 <32 hex> 12 00` | – |
| `11 00` | NodeStatus | yes |
| `14 00` | HostList | yes |

Status: `0` ok, `-1` rejected, `18` login required (documented).

## Fields

- **NodeStatus, per node:** 1 serial number, 2 main node, 3 online, 4 name, 6 model, 7 firmware, 8 IP,
  9 MAC, 13 neighbor (repeated: 1 serial number, 2 RSSI 2.4 GHz, 3 RSSI 5 GHz).
- **Failed node (observed):** online = 0, IP and firmware empty, name and model remain.
- **HostList, per entry:** 1 IP, 2 MAC, 3 connection (0 wired, 1 = 2.4 GHz, 2 = 5 GHz), 4 serial number of the
  node, 5 seconds since login, 9 RSSI (Wi-Fi only), 10 host name. Documented on the Mesh5; fields 3 and 9
  plausible on the MW12.
- **Field 9 (observed):** present on all Wi-Fi entries and no wired ones on an MW12, V1.0.0.44(13433). Who measures it and how often it changes is unconfirmed.
- **Field 6 (observed):** not a plain online flag.
- **HostList ≠ active clients (observed):** It also contains mesh nodes and unreachable devices. Wired
  devices can be assigned to the wrong node.
- RSSI is signed; the 2.4 GHz value was always 0 (observed).
- **Signal between nodes (observed):** shows how well they hear each other by radio, not which backhaul is
  used.

## Rights of the token

**Documented:** The app's command list also contains write commands (parental controls) and a query for the
mesh id and key. Whether the token permits them on the MW12 is untested. Assessment:
[../SECURITY.md](../SECURITY.md).

## Not working

The login by serial number (MW6 variant) ran into a timeout on the MW12 (observed before firmware
V1.0.0.44; not retested since).

## Open

- What does RSSI 0 mean? It is not reliable proof of a wired connection.
- What does HostList field 6 mean?

## Sources

- <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md, derived from a Mesh5)
- Protobuf encoding: <https://protobuf.dev/programming-guides/encoding/>
- `../custom_components/meshcanopy/drivers/wire.py` and `tenda_nova.py`
