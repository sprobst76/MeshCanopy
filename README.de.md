# MeshCanopy

[English](README.md) | Deutsch

**Lokale, nur lesende Home-Assistant-Integration für Mesh-WLAN-Systeme, derzeit Tenda Nova**
Version 0.4.0 (2027-01-01), [Änderungen](CHANGELOG.md) (englisch)

Liest den Zustand des Mesh im Heimnetz aus. Keine Cloud, keine Schreibbefehle an den Router.

- Je Mesh-Knoten ein Gerät: Online-Status, Anzahl der Clients (gesamt, WLAN, Kabel), IP-Adresse und
  5-GHz-Funkreichweite zu den Nachbarknoten. Firmware als zusätzlicher Sensor, standardmäßig deaktiviert.
- Automations-Blueprint, der einen ausgefallenen Knoten meldet, Start-Dashboard, Diagnose-Download ohne
  Token, Adressen und Namen.

![Demo-Dashboard mit erfundenen Daten](docs/images/dashboard.png)
*Demo mit simuliertem Router und erfundenen Namen.*

## Unterstützte Geräte und Prüfstand

Derzeit wird nur Tenda Nova unterstützt, geprüft am MW12. Weitere Treiber sind möglich, wenn jemand die
Hardware hat.

| Was | Stand |
|---|---|
| Automatische Tests | Home Assistant 2026.10.4 und ein simulierter Router |
| Version 0.4.0 an einem echten MW12, Firmware V1.0.0.44(13433) | Nur das Kommandozeilenwerkzeug (`clients`); neue Sensoren noch nicht in einem echten Home Assistant gelaufen |
| Version 0.3.0 an einem echten MW12, Firmware V1.0.0.44(13433) | Nur das Kommandozeilenwerkzeug (`hello`, `probe`) |
| Version 0.3.0 in einem echten Home Assistant (2026.12.4) mit einem echten MW12 | Per HACS installiert: Einrichtung, Sensoren, Neukonfiguration und Diagnose funktionierten. Blueprint und Dauerbetrieb nicht geprüft |
| Version 0.1.0 in einem echten Home Assistant (2026.12.4) mit einem echten MW12 | Funktionierte |
| Andere Modelle von Tenda Nova, andere Firmware | Unbekannt, [Rückmeldungen](https://github.com/sprobst76/MeshCanopy/issues) sind willkommen |

> **Kein Tenda-Produkt.** MeshCanopy ist ein unabhängiges Projekt und steht in keiner Verbindung zu Tenda.
> Tenda und Nova sind Marken ihrer Inhaber und dienen hier nur zur Bezeichnung der Geräte. Das
> Protokoll ist nicht offiziell dokumentiert und kann sich mit jeder Firmware ändern. Nutzung auf eigene
> Gefahr.

Neu: schwache WLAN-Geräte und schwächstes Signal je Knoten, siehe [Schwachstellen finden](docs/de/weak-spots_v0.4.0.md).

## Sicherheit zuerst

Der Login-Token ist ein Zugangsdatum und geht unverschlüsselt durchs LAN. Vor der Einrichtung
[SECURITY.de.md](SECURITY.de.md) lesen. Token, Mitschnitte und Seriennummern gehören nicht in Issues.

## Einrichten

Nötig sind Home Assistant ab 2026.10, ein **Android**-Handy mit der Tenda-App für den einmaligen Mitschnitt
des Tokens und ein Computer mit Python ab 3.12 zum Auslesen.

1. [Login-Token mitschneiden](docs/de/token-capture_v1.2.md)
2. [Integration installieren und einrichten](docs/de/setup_v0.3.0.md): über HACS als benutzerdefiniertes
   Repository oder von Hand. Erklärt auch die Werte und die bekannten Grenzen
3. Optional: [Start-Dashboard und Blueprint](examples/README.de.md)

Versionen vor 0.3.0 nutzten die Domain `tenda_mw12`. Eine automatische Übernahme gibt es nicht, siehe
[Changelog](CHANGELOG.md).

## Dokumentation

- [Architektur](docs/de/architecture_v0.3.0.md)
- [Sicherheit und Bedrohungsmodell](SECURITY.de.md), [Hardening](docs/de/hardening_v1.1.md)
- [Wiki](wiki/index.md) (englisch): Protokoll, Token, was Tenda dokumentiert

## Entwicklung

```
uv run pytest        # gegen einen simulierten Router
uv run ruff check
```

| Pfad | Inhalt |
|---|---|
| `custom_components/meshcanopy/` | Integration; `drivers/` enthält das Protokoll ohne Abhängigkeit von Home Assistant |
| `tools/tenda_probe.py` | Diagnose und Token-Extraktion auf der Kommandozeile |
| `blueprints/` | Automations-Blueprint |
| `examples/` | Start-Dashboard |
| `docs/en/`, `docs/de/` | Anleitungen und Hintergrund, in beiden Sprachen inhaltsgleich |
| `tests/` | Tests |

Beiträge: [CONTRIBUTING.md](CONTRIBUTING.md) (englisch).

## Verwandte Projekte

| Projekt | Bezug |
|---|---|
| [nedobylskiy/tenda-nova-cli](https://github.com/nedobylskiy/tenda-nova-cli) | Kommandozeilenwerkzeug für Tenda Nova (MIT). Seine Protokollnotizen, am Mesh5 ermittelt, sind die Grundlage des Tenda-Treibers |
| [kamiljaworski88/tenda_mw6_ha](https://github.com/kamiljaworski88/tenda_mw6_ha) | Home-Assistant-Integration für den MW6 mit Token |
| [yanvigdev/tenda_mw6_ha](https://github.com/yanvigdev/tenda_mw6_ha) | Home-Assistant-Integration für den MW6 mit Anmeldung per Seriennummer, ohne Mitschnitt |

Danke an die Autoren. Der Protokoll-Parser von MeshCanopy ist nach der öffentlichen
[Protobuf-Spezifikation](https://protobuf.dev/programming-guides/encoding/) und diesen Protokollnotizen
geschrieben.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
