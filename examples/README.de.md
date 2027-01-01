# Start-Dashboard und Blueprint (v1.1, 2027-01-01)

[English](README.md) | Deutsch

Gilt für MeshCanopy ab 0.3.0.

## Blueprint: ausgefallenen Knoten melden

[node_offline.yaml](../blueprints/automation/meshcanopy/node_offline.yaml) führt beliebige Aktionen aus, wenn ein
Knoten eine Weile offline ist. HACS installiert es nicht mit der Integration. Die Texte darin sind englisch.

1. Einstellungen → Automationen & Szenen → Blueprints → Blueprint importieren, diese Adresse eingeben:
   `https://github.com/sprobst76/MeshCanopy/blob/main/blueprints/automation/meshcanopy/node_offline.yaml`
2. Daraus eine Automation erstellen: die Konnektivitätssensoren, die Wartezeit (Standard 5 Minuten) und die
   Aktionen wählen, zum Beispiel eine Benachrichtigung mit dem Text `{{ node_name }} ist offline.`

Verfügbare Variablen: `node_name` und `minutes`. Fällt der Hauptknoten aus, ist das ganze Mesh „Nicht
verfügbar“ und das Blueprint löst nicht aus.

## Dashboard

[dashboard.de.yaml](dashboard.de.yaml) zeigt je Knoten Status, Clients, schwache Clients, schwächstes Signal und
IP-Adresse, dazu 24-Stunden-Verläufe, auch das schwächste Signal aller Knoten. Es nutzt nur eingebaute Karten.

1. Unter Entwicklerwerkzeuge → Zustände nach `konnektivitat` suchen und die Namensteile der eigenen
   Knoten notieren. Aus einem Knoten „Café“ wird `cafe`, aus „Raum 1“ wird `raum_1`.
2. In einer Kopie von `dashboard.de.yaml` `knoten_1` und `knoten_2` durch diese Namensteile ersetzen,
   `Knoten 1` und `Knoten 2` durch die Anzeigenamen. Für weitere Knoten den Abschnitt kopieren.
3. Einstellungen → Dashboards → Dashboard hinzufügen → „Neues Dashboard von Grund auf“.
4. Das neue Dashboard öffnen, Bearbeiten → Drei-Punkte-Menü → Raw-Konfigurationseditor, Inhalt ersetzen,
   speichern. Ein bestehendes Dashboard so nicht überschreiben.

## Entitäts-IDs

Home Assistant bildet die ID beim ersten Anlegen aus Knotenname und Entitätsname in der
Systemsprache. Spätere Umbenennungen ändern sie nicht.

| Deutsch | Englisch |
|---|---|
| `binary_sensor.<knoten>_konnektivitat` | `binary_sensor.<knoten>_connectivity` |
| `sensor.<knoten>_clients` | `sensor.<knoten>_clients` |
| `sensor.<knoten>_clients_wlan` | `sensor.<knoten>_wi_fi_clients` |
| `sensor.<knoten>_clients_kabel` | `sensor.<knoten>_wired_clients` |
| `sensor.<knoten>_ip_adresse` | `sensor.<knoten>_ip_address` |
| `sensor.<knoten>_schwache_wlan_clients` | `sensor.<knoten>_weak_wi_fi_clients` |
| `sensor.<knoten>_schwachstes_wlan_signal` | `sensor.<knoten>_weakest_wi_fi_signal` |
| `sensor.<knoten>_firmware` (standardmäßig deaktiviert) | `sensor.<knoten>_firmware` (standardmäßig deaktiviert) |
| `sensor.<knoten>_funkreichweite_zu_<nachbar>_5_ghz` | `sensor.<knoten>_radio_reach_to_<nachbar>_5_ghz` |

## Hinweise

- „Entität nicht gefunden“: ID in den Entwicklerwerkzeugen nachsehen. Funksensoren gibt es nur für
  Paare, die der Router als Nachbarn meldet.
- Funkreichweite „Unbekannt“ bedeutet, dass der Router 0 meldet. Das ist kein Nachweis für ein Kabel.
- „Schwach“ heißt -75 dBm oder niedriger. Das ist eine Faustregel, kein vom Router vorgegebener Grenzwert.
  Schwache Clients zählt die Clients mit höchstens diesem Wert; das schwächste Signal ist der niedrigste Wert des Knotens.
- Ist ein Knoten offline, sind seine übrigen Sensoren „Nicht verfügbar“.

## Prüfstand

Automatische Tests prüfen, dass die Dashboards gültiges YAML sind, dass die Integration alle IDs anlegt und
dass das Blueprint in Home Assistant 2026.10.4 auslöst. Im Browser dargestellt wurde nur das englische
Dashboard, in der Demo mit simulierten Daten. Die Darstellung des deutschen Dashboards und der Import über die
Adresse wurden nicht geprüft.

## Quellen

- `custom_components/meshcanopy/translations/`, `tests/meshcanopy/test_dashboard.py`,
  `tests/meshcanopy/test_blueprint.py`
- Dashboards in Home Assistant: <https://www.home-assistant.io/dashboards/>
- Blueprints in Home Assistant: <https://www.home-assistant.io/docs/automation/using_blueprints/>
