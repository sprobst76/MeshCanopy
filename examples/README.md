# Starter dashboard and blueprint (v1.1, 2027-01-01)

English | [Deutsch](README.de.md)

Applies to MeshCanopy 0.3.0 or later.

## Blueprint: report an offline node

[node_offline.yaml](../blueprints/automation/meshcanopy/node_offline.yaml) runs any actions when a node has been
offline for a while. HACS does not install it along with the integration.

1. Settings → Automations & scenes → Blueprints → Import blueprint, enter this address:
   `https://github.com/sprobst76/MeshCanopy/blob/main/blueprints/automation/meshcanopy/node_offline.yaml`
2. Create an automation from it: choose the connectivity sensors, the waiting time (default 5 minutes) and the
   actions, for example a notification with the message `{{ node_name }} is offline.`

Available variables: `node_name` and `minutes`. If the main node fails, the whole mesh is "Unavailable" and the
blueprint does not trigger.

## Dashboard

[dashboard.en.yaml](dashboard.en.yaml) shows status, clients, weak clients, weakest signal and IP address per node,
plus 24-hour histories, including the weakest signal of all nodes. It
uses built-in cards only.

1. Under Developer tools → States, search for `connectivity` and note the name parts of your nodes.
   A node "Café" becomes `cafe`, "Room 1" becomes `room_1`.
2. In a copy of `dashboard.en.yaml`, replace `node_1` and `node_2` with these name parts, and `Node 1` and
   `Node 2` with the display names. Copy the section for further nodes.
3. Settings → Dashboards → Add dashboard → "New dashboard from scratch".
4. Open the new dashboard, Edit → three-dot menu → Raw configuration editor, replace the content, save.
   Do not overwrite an existing dashboard this way.

## Entity ids

Home Assistant builds the id when the entity is first created, from the node name and the entity name in
the system language. Later renames do not change it.

| English | German |
|---|---|
| `binary_sensor.<node>_connectivity` | `binary_sensor.<node>_konnektivitat` |
| `sensor.<node>_clients` | `sensor.<node>_clients` |
| `sensor.<node>_wi_fi_clients` | `sensor.<node>_clients_wlan` |
| `sensor.<node>_wired_clients` | `sensor.<node>_clients_kabel` |
| `sensor.<node>_ip_address` | `sensor.<node>_ip_adresse` |
| `sensor.<node>_weak_wi_fi_clients` | `sensor.<node>_schwache_wlan_clients` |
| `sensor.<node>_weakest_wi_fi_signal` | `sensor.<node>_schwachstes_wlan_signal` |
| `sensor.<node>_firmware` (disabled by default) | `sensor.<node>_firmware` (disabled by default) |
| `sensor.<node>_radio_reach_to_<neighbor>_5_ghz` | `sensor.<node>_funkreichweite_zu_<neighbor>_5_ghz` |

## Notes

- "Entity not found": look up the id in the developer tools. Radio sensors exist only for pairs that the
  router reports as neighbors.
- Radio reach "Unknown" means that the router reports 0. This is not proof of a cable.
- "Weak" means -75 dBm or lower. This is a rule of thumb, not a limit set by the router. Weak clients count the
  clients at that value or lower; the weakest signal is the lowest value of the node.
- If a node is offline, its other sensors are "Unavailable".

## Verification status

Automated tests check that the dashboards are valid YAML, that the integration creates all ids, and that the
blueprint triggers in Home Assistant 2026.10.4. Only the English dashboard was rendered in a browser, in the
demo with simulated data. The German dashboard's rendering and the import by address were not checked.

## Sources

- `custom_components/meshcanopy/translations/`, `tests/meshcanopy/test_dashboard.py`,
  `tests/meshcanopy/test_blueprint.py`
- Dashboards in Home Assistant: <https://www.home-assistant.io/dashboards/>
- Blueprints in Home Assistant: <https://www.home-assistant.io/docs/automation/using_blueprints/>
