# Changelog

## 0.4.0 (2027-01-01)

### Added

- Per node: sensors "Weak Wi-Fi clients" (signal of -75 dBm or lower) and "Weakest Wi-Fi signal".
- Command line tool: `clients` lists the Wi-Fi devices, weakest first; `--no-names` anonymises the output.
- Guide "Find weak spots", dashboard tiles for the new sensors, local demo with screenshot (`tools/demo.py`).

## 0.3.0 (2027-01-01)

First public release.

### Breaking

- The integration is now called MeshCanopy and its domain is `meshcanopy` instead of `tenda_mw12`. There is no
  automatic migration. In this order: delete the old entry under Settings → Devices & services, delete the
  folder `custom_components/tenda_mw12`, install `custom_components/meshcanopy`, restart, add "MeshCanopy"
  with the same address and token. Devices are created anew. If the old entry was deleted first, entity ids
  follow the usual pattern again; ids that were renamed by hand have to be renamed again.
- The firmware sensor is disabled by default. The device page shows the firmware anyway.
- Command line tool: the file is now `tools/tenda_probe.py` and needs Python 3.12 or later and the complete
  repository. The output changed: no 2.4 GHz values, an RSSI of 0 appears as `unknown`, client counts do not
  include mesh nodes.

### Added

- Reconfigure: change the address and optionally the token of an existing entry.
- Diagnostics download without token, addresses, names and ids.
- Blueprint that runs actions when a node is offline.
- Own icon, entity icons.

### Changed

- The protocol code is shared by the integration and the command line tool (`drivers/`) and was rewritten.
- Stricter check of responses: one without a status, for another command or cut off by an early close is a
  protocol error. Setup then reports an unsupported response instead of an unreachable router.
- Setup requires that the router reports a main node. Reauthentication accepts only the same mesh.
- At most 32 devices per entry, also across polls.
- Error messages of the command line tool contain no received bytes.

### Fixed

- No signal sensors with a provisional name for neighbors that have not reported their name yet.

## 0.2.1 (2027-01-01)

- Hardening: only literal local IP addresses, overall deadline, limits and cleaning of router data.

## 0.2.0 (2027-01-01)

- Mesh nodes no longer count as clients; Wi-Fi and wired clients are counted separately.
- "Radio reach" instead of "signal".

## 0.1.0 (2027-01-01)

- First version, not published.
