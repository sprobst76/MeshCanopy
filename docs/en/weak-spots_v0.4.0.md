# Finding weak spots with MeshCanopy (v0.4.0, 2027-01-01)

English | [Deutsch](../de/weak-spots_v0.4.0.md)

Applies to MeshCanopy 0.4.0. This guide explains how to find devices and places with a weak Wi-Fi signal and
what to try next. Set up the integration first ([setup_v0.3.0.md](setup_v0.3.0.md)), or use the command line
tool, which needs no Home Assistant.

## Where to look

**In Home Assistant,** each node has two sensors for this:

| Sensor | Meaning |
|---|---|
| Weak Wi-Fi clients | Number of Wi-Fi devices at this node with a signal of -75 dBm or lower |
| Weakest Wi-Fi signal | Lowest signal of a Wi-Fi device at this node, in dBm |

- If the node has Wi-Fi devices but none of them reports a signal, both sensors are "Unknown".
- If the node has no Wi-Fi devices, "Weak Wi-Fi clients" is 0 and "Weakest Wi-Fi signal" is "Unknown".
- Devices without a reading are not counted as weak.

**On the command line,** you see which device it is. Run this in the project folder, with the token in `.env`
(see [token-capture_v1.2.md](token-capture_v1.2.md)):

```
python3 tools/tenda_probe.py clients <IP>
```

It lists the Wi-Fi devices with signal, band and node, the weakest first. Devices without a reading come last.
Wired devices are only counted.

## What the value means

The signal strength is given in dBm. The numbers are negative, and closer to 0 is stronger: -50 dBm is better
than -80 dBm.

The router reports one value per Wi-Fi device. **It is not confirmed who measures it** (the node or the device)
or how often the router updates it. Treat it as an indication, not as a measurement.

## What counts as weak

MeshCanopy counts a signal of **-75 dBm or lower** as weak. This threshold is our own recommendation, derived
from the following published values; it is not a standard.

| Signal | Statement | Source |
|---|---|---|
| -67 dBm | "Very Good", voice and video streaming | [1] |
| -70 dBm | "Okay", e-mail and web | [1] |
| -80 dBm | "Not Good" | [1] |
| -90 dBm | "Unusable" | [1] |
| -70 dBm | iPhone and iPad start looking for a better access point below this value | [2] |
| -75 dBm | Mac starts looking for a better access point below this value | [2] |

Reasoning (our own): at -75 dBm these Apple devices would already be looking for a better node. A device that
stays there probably has no better choice, or it sticks to its node. One threshold is used for both bands.

**Caveat:** Both sources describe what the end device receives. [1] calls its levels recommendations only. If
the node measures the device instead, the values apply only approximately.

## From observation to next step

The causes are working hypotheses of our own, not a diagnosis. Change one thing at a time and check again.

| Observation | Likely cause | Next step |
|---|---|---|
| One device is permanently weak | Location or antenna of the device | Move the device and compare; try another device in the same place |
| Several devices at one node are permanently weak | Gap between nodes | Move the node; check several places with one device |
| A device is weak although another node is closer | The device does not switch nodes | Turn Wi-Fi on the device off and on, then check again |
| Weak only at certain times | The device moves, or the surroundings change | Compare the history of both sensors by time of day |
| Signal is good, but the connection is slow | Not the signal | Measure with `iperf3`; ping the router and the nodes |
| Radio reach between two nodes is weak | Matters only if the node is connected by radio | Check the connection type in the Tenda app |

To check a place, stay there with a Wi-Fi device, use it briefly, wait a few minutes (our own recommendation)
and then run `clients` again.

For a longer view, the history of the sensors and the
[statistics graph card](https://www.home-assistant.io/dashboards/statistics-graph/) help. By default Home
Assistant removes individual states after 10 days and keeps hourly statistics [3].

## Limits

- **Only connected devices.** A place without a device is not measured, and a device that has dropped out does
  not appear as weak. A low count is no proof of good coverage.
- **Snapshot.** Home Assistant polls every 60 seconds, the command line tool asks once. Short drops between two
  polls are missed. The client list can contain devices that are no longer reachable.
- **Bands are not comparable.** 2.4 GHz and 5 GHz behave differently, so the same value does not mean the same
  thing on both. The node sensors do not show the band; `clients` does.
- **Signal is not speed.** The value says nothing about throughput, noise, channel load or problems with the
  internet connection.
- **No backhaul path.** The radio reach between nodes only shows how well they hear each other, not which way
  the data takes.

## Privacy

- The two sensors contain only numbers per node. Their history still shows when devices were near a node, and it
  is part of Home Assistant backups if the database is included.
- The output of `clients` contains device names, node names and, for devices without a name, local IP addresses.
  Before you share it, use `--no-names`, which prints numbers for devices and nodes and no addresses:

  ```
  python3 tools/tenda_probe.py clients <IP> --no-names
  ```

- Check screenshots of dashboards for room and device names before publishing them.
- More on the token and on residual risks: [../../SECURITY.md](../../SECURITY.md).

## Sources

Retrieved 2027-01-01.

1. Signal levels (formerly MetaGeek), recommendations only according to the page:
   <https://www.oscium.com/training/understanding-rssi/>
2. Apple, thresholds for switching the access point: <https://support.apple.com/102002>
3. Home Assistant, statistics and retention:
   <https://contributors.home-assistant.io/data/reference/statistics/>,
   <https://www.home-assistant.io/integrations/recorder/>
