# Capturing and testing the login token (v1.2, 2027-01-01)

English | [Deutsch](../de/token-capture_v1.2.md)

Applies to MeshCanopy 0.3.0 and the Tenda Nova driver. Needed once, and again if the router rejects the token.

## Requirements

- An **Android** phone with the Tenda WiFi app, signed in to the mesh. A way with an iPhone was not tested.
- A computer on the same network with **Python 3.12 or later** (`python3 --version`, on Windows
  `py --version`). Home Assistant is not needed on it.
- The complete repository, because the tool uses the protocol code of the integration:
  `git clone https://github.com/sprobst76/MeshCanopy.git`, or on GitHub "Code" → "Download ZIP" and unpack.

Run the commands below in the project folder. On Windows, write `py` instead of `python3`. The tool was run
on Linux only.

## Capture

1. Install [PCAPdroid](https://emanuele-f.github.io/PCAPdroid/) on the phone. Connect to the home Wi-Fi, turn
   off any VPN.
2. Close the Tenda WiFi app completely (force stop).
3. In PCAPdroid: output "PCAP file", target app "Tenda WiFi", start the capture.
   PCAPdroid uses Android's VPN interface for this.
4. Open the Tenda app and wait until the node overview appears. Stop the capture.
5. Copy the capture file to the computer, then:

   ```
   python3 tools/tenda_probe.py extract <file>.pcap
   python3 tools/tenda_probe.py probe <IP>
   ```
6. Delete the capture file, also on the phone: it contains the token and possibly account data.

`<IP>` is the address of the main node.

The token is a credential, see [../../SECURITY.md](../../SECURITY.md). It ends up in `.env` in the project folder
(mode 600, excluded by `.gitignore`) and is never printed by the tool. The output of `probe` contains node
names and local IP addresses: replace them before you post it.

## Interpreting the result

| Output | Meaning |
|---|---|
| `token 2/2: accepted` and a node list | Login works. The number tells which token is the right one |
| `router rejected the login token` for all tokens | Capture again |
| `connection failed: …` | Wrong address, not the main node, or no answer in time |
| `invalid response: …` | Something else answers there, or the model or firmware is not supported |
| `no LOGIN frame with a 32-hex token in this capture` | The app did not log in locally over TCP 9000 or uses a different format |

`python3 tools/tenda_probe.py hello <IP>` checks without a token whether the device speaks the protocol
(`GET_STA: status=0`).

In the node list, `clients` does not include the mesh nodes, and `rssi_5g=unknown` means that the router
reports 0.

## Sources

- <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md, README; tested on the Mesh5)
- PCAPdroid, dump modes: <https://emanuele-f.github.io/PCAPdroid/dump_modes>
- Own test on the MW12, firmware V1.0.0.44(13433)
