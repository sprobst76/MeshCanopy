# Setting up MeshCanopy in Home Assistant (v0.3.0, 2027-01-01)

English | [Deutsch](../de/setup_v0.3.0.md)

Applies to MeshCanopy 0.3.0, domain `meshcanopy`. It reads the mesh state locally over TCP 9000, without the
Tenda cloud. It sends only login and read commands and changes nothing on the router.

## Requirements

- Home Assistant 2026.10 or later. The automated tests use 2026.10.4 and a simulated router. Version 0.3.0 also
  ran in 2026.12.4 with an MW12 on firmware V1.0.0.44(13433).
- Home Assistant reaches the main node (`<IP>`, look it up in the Tenda app or the router) on TCP 9000.
- A captured login token, see [token-capture_v1.2.md](token-capture_v1.2.md).
- Recommended: assign the main node a fixed IP in the router.
- If `tenda_mw12` (MeshCanopy before 0.3.0) or an MW6 integration (`tenda_mw6_ha`) is set up: remove it first.

## 1. Install

**With HACS** ([installation of HACS](https://www.hacs.xyz/docs/use/)):

1. HACS → three-dot menu → Custom repositories.
2. Repository `https://github.com/sprobst76/MeshCanopy`, type "Integration", add.
3. Open "MeshCanopy" in HACS, download, restart Home Assistant.

**By hand:** Download the repository ("Code" → "Download ZIP" or `git clone`). Copy the folder
`custom_components/meshcanopy` into the Home Assistant configuration directory (for example via Samba or SSH), so
that `/config/custom_components/meshcanopy/manifest.json` exists. Then restart Home Assistant.

## 2. Get the token from `.env`

A capture can yield two tokens, of which only one works. To see which one, run this in the project folder (it
does not print the token, on Windows with `py`):

```
python3 tools/tenda_probe.py probe <IP>
```

`token 2/2: accepted` means: the second one is right (as observed on the MW12). Copy this second token to the
clipboard without showing it in the terminal:

| System | Command |
|---|---|
| Linux, Wayland | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| wl-copy` |
| Linux, X11 | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| xclip -selection clipboard` |
| macOS | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| pbcopy` |
| Windows, PowerShell | `(@(Get-Content .env) -match '^TENDA_TOKENS=' -replace '^TENDA_TOKENS=' -split ',')[1] \| Set-Clipboard` |

For the first token use `-f1`, in PowerShell `[0]`. The commands for X11, macOS and Windows are untested.
Alternatively open `.env` in an editor and copy the 32 characters before or after the comma.

After pasting, copy something else, and delete the token from the clipboard history if your system keeps one.

## 3. Add to Home Assistant

Settings → Devices & services → Add integration → "MeshCanopy".

| Field | Input |
|---|---|
| IP address of the main node | `<IP>`, a local IP address only, no name |
| Login token | the copied token (32 hex characters) |

| Message | Remedy |
|---|---|
| "… exactly 32 hex characters …" | Paste only one token, without `TENDA_TOKENS=` and without the comma |
| "The address must be a local IP address …" | Enter the IP address instead of a name |
| "The router rejected this token …" | Try the other token, otherwise capture again |
| "The router is unreachable …" | Check the IP; test: `python3 tools/tenda_probe.py hello <IP>` |
| "The device answered in an unexpected way …" | Check that it is the main node. Otherwise the model or firmware is not supported: please open a [device report](https://github.com/sprobst76/MeshCanopy/issues) |

## What is shown

One device per node, polled every 60 seconds:

| Entity | Meaning |
|---|---|
| Connectivity | Node online. Off if it is reported offline or disappears from the list |
| Weak Wi-Fi clients, Weakest Wi-Fi signal | Devices at -75 dBm or lower and the lowest value per node, see [find weak spots](weak-spots_v0.4.0.md) |
| Clients, Wi-Fi clients, Wired clients | Devices at the node according to the router, without the mesh nodes themselves |
| IP address | as reported by the node |
| Firmware | as reported by the node. Disabled by default, because the device page shows it anyway |
| Radio reach to *neighbor* (5 GHz) | How well the nodes hear each other by radio, in dBm. Says nothing about whether a cable is used |

Individual client devices are not created. A starter dashboard and a blueprint that reports offline nodes are
in [../../examples/README.md](../../examples/README.md).

## Changes later

- **New address or token:** Settings → Devices & services → MeshCanopy → three-dot menu of the entry →
  Reconfigure. Leave the token empty to keep the stored one. Only the same mesh is accepted.
- **Token rejected** (for example after a firmware update): Home Assistant asks you to sign in again. Capture
  again and enter the token there.
- **Node renamed in the Tenda app:** The device name follows automatically. The names of the signal sensors
  follow after reloading the integration.
- **Node permanently removed:** The device can be deleted on its device page once the router no longer
  reports it.

## Notes and limits

- **Signal "Unknown":** For some node pairs the router reports the value 0. What 0 means is not confirmed,
  so the integration shows "Unknown". This is **not proof** of a wired connection.
- **2.4 GHz:** On the MW12 these neighbor values were always 0, so there are no sensors for them.
- **Offline nodes:** All sensors except "Connectivity" become "Unavailable". A node that is already offline
  during setup is provisionally called "Tenda xxxx" until it reports its name. Signal sensors of its neighbors
  are created only then.
- **Main node unreachable:** All entities become "Unavailable", not "off".
- **Clients:** The list can contain devices that are no longer reachable.
- **At most 32 devices per entry.** Further nodes are ignored, with a warning in the log. Deleting devices of
  removed nodes makes room.

## Reporting problems

In the diagnostics file (three-dot menu of the entry → Download diagnostics), the part `data` comes from
MeshCanopy and contains no token, addresses, names or ids. Home Assistant adds general information about the
installation, such as other custom integrations. Logs and the output of `tenda_probe.py` may contain node names and local addresses: replace them.

## Privacy

Risks and recommendations regarding the token: [../../SECURITY.md](../../SECURITY.md).

- As with other integrations, the token is stored unencrypted in `/config/.storage` and therefore also in
  Home Assistant backups.
- Serial numbers are hashed as soon as they are read and appear neither in entities nor in logs in plain
  text. Do not publish the ids of devices and entities from the registry
  ([reason](hardening_v1.1.md#residual-risks)). Do not copy `.env` to Home Assistant.

## Sources

- Protocol: <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md; derived from a Mesh5)
- Own tests on the MW12, firmware V1.0.0.44(13433), 2027-01-01
- HACS, custom repositories: <https://www.hacs.xyz/docs/faq/custom_repositories/>
- Home Assistant, location of custom integrations:
  <https://developers.home-assistant.io/docs/creating_integration_file_structure/>
