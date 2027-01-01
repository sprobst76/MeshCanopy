# Architektur von MeshCanopy (v0.3.0, 2027-01-01)

[English](../en/architecture_v0.3.0.md) | Deutsch

Gilt für MeshCanopy 0.3.0, Domain `meshcanopy`.

## Überblick

```
Home Assistant
  config_flow ──┐
  coordinator ──┼─► drivers/tenda_nova.py ──TCP 9000──► Hauptknoten (<IP>) ──► Mesh
       │        │        (blockierend, läuft im Executor)
       ├─ Geräte-Registry (ein Gerät je Knoten)
       └─ binary_sensor / sensor (über entity.py)

tools/tenda_probe.py ──► derselbe Treiber, ohne Home Assistant
```

Nur der Hauptknoten wird abgefragt. Er liefert den Zustand aller Knoten.

## Module (`custom_components/meshcanopy/`)

| Datei | Aufgabe |
|---|---|
| `drivers/base.py` | Für alle Treiber gemeinsam: Fehler, Datenklasse `MeshNode`, Protokoll `MeshDriver`, Obergrenzen, Adressprüfung |
| `drivers/tenda_nova.py` | Tenda Nova: Anmeldung, Abfragen, Parsen. Nur Lesebefehle |
| `drivers/wire.py` | Übertragungsformat: Frames und Protobuf-Felder |
| `coordinator.py` | Abfrage alle 60 s, Fehlerübersetzung, Pflege der Geräte-Registry, Grenze von 32 Geräten |
| `config_flow.py` | Einrichtung (IP, Token), erneute Anmeldung und Neukonfiguration |
| `entity.py` | Basisklasse; legt Entitäten auch für später auftauchende Knoten an |
| `sensor.py` | Clients, IP, Firmware (standardmäßig deaktiviert), 5-GHz-Signal je Nachbar |
| `binary_sensor.py` | Online-Status |
| `diagnostics.py` | Diagnose-Download als Positivliste |
| `const.py`, `__init__.py` | Konstanten, Laden und Entladen |

`drivers/` nutzt nur die Python-Standardbibliothek und läuft ab Python 3.12.

## Ablauf einer Abfrage

1. Neue TCP-Verbindung, `GET_STA`, `LOGIN` mit Token.
2. `NodeStatus` und `HostList` lesen, Verbindung schließen.
3. `parse_nodes` verbindet beides; Clients sind die HostList-Einträge je Knoten ohne Mesh-Knoten, getrennt
   nach WLAN und Kabel.
4. Der Coordinator aktualisiert Geräte und Entitäten.

## Fehlerbehandlung

| Treiber-Fehler | Im Betrieb | In den Einrichtungsdialogen |
|---|---|---|
| `MeshAuthError` (Status -1) | Erneute Anmeldung wird angefordert | `invalid_auth` |
| `MeshConnectionError` | Aktualisierung fehlgeschlagen, Entitäten nicht verfügbar | `cannot_connect` |
| `MeshProtocolError` | Aktualisierung fehlgeschlagen, Entitäten nicht verfügbar | `unsupported_response` |
| `MeshAddressError` | Aktualisierung fehlgeschlagen, Entitäten nicht verfügbar | `invalid_host` |

Als Protokollfehler gelten auch eine Antwort ohne Status, eine Antwort zu einem anderen Befehl und eine
vorzeitig geschlossene Verbindung.

## Entscheidungen

| Entscheidung | Grund |
|---|---|
| Eigene Integration | Die vorhandenen MW6-Integrationen fragen den Knotenstatus nicht ab |
| Rein lesend | Kein Risiko für das Netz |
| Treibermodule, aber keine Treiberauswahl | Es gibt nur einen Treiber. Eine Auswahl wäre ungeprüfter Code |
| Knoten-ID = gekürzter Hash der Seriennummer | Stabil, und die Seriennummer erscheint nicht im Klartext. Ein Hash ist keine Geheimhaltung, siehe [Hardening](hardening_v1.1.md) |
| RSSI 0 = „Unbekannt“ | Bedeutung unbestätigt |
| Keine Client-Entitäten | Nicht im Umfang, und personenbezogene Daten |
| Firmware-Sensor deaktiviert | Die Geräteseite zeigt die Firmware ohnehin |
| Nur wörtliche lokale IP-Adressen | Der Token geht unverschlüsselt an diese Adresse, siehe [Hardening](hardening_v1.1.md) |
| Kurzlebige Verbindung je Abfrage | Keine Sitzungsverwaltung nötig |
| Diagnose als Positivliste | Die Datei ist für öffentliche Issues gedacht; neue Felder dürfen dort nicht versehentlich erscheinen |

## Tests

`uv run pytest` (Home-Assistant-Testkern 2026.10.4, simulierter Router). Das deckt auch das
Kommandozeilenwerkzeug ab, das dafür in einem Prozess ohne Home Assistant startet.

## Quellen

- Quellcode in diesem Repo
- <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md)
- <https://protobuf.dev/programming-guides/encoding/>
- <https://developers.home-assistant.io/docs/creating_integration_file_structure/>
