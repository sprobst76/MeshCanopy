# MeshCanopy in Home Assistant einrichten (v0.3.0, 2027-01-01)

[English](../en/setup_v0.3.0.md) | Deutsch

Gilt für MeshCanopy 0.3.0, Domain `meshcanopy`. Die Integration liest den Mesh-Zustand lokal über TCP 9000,
ohne Tenda-Cloud. Sie sendet nur Anmelde- und Lesebefehle und ändert nichts am Router.

## Voraussetzungen

- Home Assistant ab 2026.10. Die automatischen Tests nutzen 2026.10.4 und einen simulierten Router. Version
  0.3.0 lief außerdem in 2026.12.4 mit einem MW12, Firmware V1.0.0.44(13433).
- Home Assistant erreicht den Hauptknoten (`<IP>`, in der Tenda-App oder im Router nachsehen) auf TCP 9000.
- Ein mitgeschnittener Login-Token, siehe [token-capture_v1.2.md](token-capture_v1.2.md).
- Empfohlen: dem Hauptknoten im Router eine feste IP zuweisen.
- Falls `tenda_mw12` (MeshCanopy vor 0.3.0) oder eine MW6-Integration (`tenda_mw6_ha`) eingerichtet ist: vorher
  entfernen.

## 1. Installieren

**Über HACS** ([Installation von HACS](https://www.hacs.xyz/docs/use/)):

1. HACS → Drei-Punkte-Menü → Benutzerdefinierte Repositories.
2. Repository `https://github.com/sprobst76/MeshCanopy`, Typ „Integration“, hinzufügen.
3. „MeshCanopy“ in HACS öffnen, herunterladen, Home Assistant neu starten.

**Von Hand:** Das Repository herunterladen („Code“ → „Download ZIP“ oder `git clone`). Den Ordner
`custom_components/meshcanopy` in das Konfigurationsverzeichnis von Home Assistant kopieren (z. B. per Samba oder
SSH), sodass `/config/custom_components/meshcanopy/manifest.json` existiert. Dann Home Assistant neu starten.

## 2. Token aus der `.env` holen

Ein Mitschnitt kann zwei Tokens liefern, von denen nur einer funktioniert. Welcher, zeigt im Projektordner
(ohne den Token auszugeben, unter Windows mit `py`):

```
python3 tools/tenda_probe.py probe <IP>
```

`token 2/2: accepted` heißt: der zweite ist richtig (so am MW12 beobachtet). Diesen zweiten Token in die
Zwischenablage kopieren, ohne dass er im Terminal erscheint:

| System | Befehl |
|---|---|
| Linux, Wayland | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| wl-copy` |
| Linux, X11 | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| xclip -selection clipboard` |
| macOS | `sed -n 's/^TENDA_TOKENS=//p' .env \| cut -d, -f2 \| tr -d '\n' \| pbcopy` |
| Windows, PowerShell | `(@(Get-Content .env) -match '^TENDA_TOKENS=' -replace '^TENDA_TOKENS=' -split ',')[1] \| Set-Clipboard` |

Für den ersten Token `-f1` verwenden, in PowerShell `[0]`. Die Befehle für X11, macOS und Windows sind
ungeprüft. Alternativ `.env` im Editor öffnen und die 32 Zeichen vor oder hinter dem Komma kopieren.

Nach dem Einfügen etwas anderes kopieren und den Token aus dem Verlauf der Zwischenablage löschen, falls das
System einen führt.

## 3. In Home Assistant hinzufügen

Einstellungen → Geräte & Dienste → Integration hinzufügen → „MeshCanopy“.

| Feld | Eingabe |
|---|---|
| IP-Adresse des Hauptknotens | `<IP>`, nur eine lokale IP-Adresse, kein Name |
| Login-Token | der kopierte Token (32 Hex-Zeichen) |

| Meldung | Abhilfe |
|---|---|
| „… genau 32 Hex-Zeichen …“ | Nur einen Token einfügen, ohne `TENDA_TOKENS=` und ohne Komma |
| „Die Adresse muss eine lokale IP-Adresse sein …“ | Die IP-Adresse statt eines Namens eintragen |
| „Der Router hat diesen Token abgelehnt …“ | Den anderen Token probieren, sonst neu mitschneiden |
| „Der Router ist nicht erreichbar …“ | IP prüfen; Test: `python3 tools/tenda_probe.py hello <IP>` |
| „Das Gerät hat unerwartet geantwortet …“ | Prüfen, ob es der Hauptknoten ist. Sonst werden Modell oder Firmware nicht unterstützt: bitte einen [Gerätebericht](https://github.com/sprobst76/MeshCanopy/issues) eröffnen |

## Was angezeigt wird

Je Knoten ein Gerät, Abfrage alle 60 Sekunden:

| Entität | Bedeutung |
|---|---|
| Konnektivität | Knoten online. Aus, wenn er offline gemeldet wird oder aus der Liste verschwindet |
| Schwache WLAN-Clients, Schwächstes WLAN-Signal | Geräte mit höchstens -75 dBm und der niedrigste Wert je Knoten, siehe [Schwachstellen finden](weak-spots_v0.4.0.md) |
| Clients, Clients WLAN, Clients Kabel | Geräte am Knoten laut Router, ohne die Mesh-Knoten selbst |
| IP-Adresse | wie vom Knoten gemeldet |
| Firmware | wie vom Knoten gemeldet. Standardmäßig deaktiviert, weil die Geräteseite sie ohnehin zeigt |
| Funkreichweite zu *Nachbar* (5 GHz) | Wie gut sich die Knoten per Funk hören, in dBm. Sagt nichts darüber, ob ein Kabel genutzt wird |

Einzelne Client-Geräte werden nicht angelegt. Ein Start-Dashboard und ein Blueprint, der ausgefallene Knoten
meldet, liegen unter [../../examples/README.de.md](../../examples/README.de.md).

## Spätere Änderungen

- **Neue Adresse oder neuer Token:** Einstellungen → Geräte & Dienste → MeshCanopy → Drei-Punkte-Menü des
  Eintrags → Neu konfigurieren. Den Token leer lassen, um den gespeicherten zu behalten. Nur dasselbe Mesh
  wird akzeptiert.
- **Token abgelehnt** (z. B. nach einem Firmware-Update): Home Assistant fordert zur erneuten Anmeldung auf.
  Neu mitschneiden und den Token dort eintragen.
- **Knoten in der Tenda-App umbenannt:** Der Gerätename folgt automatisch. Die Namen der Signal-Sensoren
  folgen nach dem Neuladen der Integration.
- **Knoten dauerhaft entfernt:** Das Gerät lässt sich auf seiner Geräteseite löschen, sobald der Router es
  nicht mehr meldet.

## Hinweise und Grenzen

- **Signal „Unbekannt“:** Für manche Knotenpaare meldet der Router den Wert 0. Was 0 bedeutet, ist nicht
  bestätigt. Die Integration zeigt deshalb „Unbekannt“. Das ist **kein Nachweis** für eine Kabelverbindung.
- **2,4 GHz:** Am MW12 waren diese Nachbarwerte immer 0, daher gibt es keine Sensoren dafür.
- **Offline-Knoten:** Alle Sensoren außer „Konnektivität“ werden „Nicht verfügbar“. Ein Knoten, der schon bei
  der Einrichtung offline ist, heißt vorläufig „Tenda xxxx“, bis er seinen Namen meldet. Erst dann entstehen
  die Signal-Sensoren seiner Nachbarn.
- **Hauptknoten nicht erreichbar:** Alle Entitäten werden „Nicht verfügbar“, nicht „aus“.
- **Clients:** Die Liste kann Geräte enthalten, die nicht mehr erreichbar sind.
- **Höchstens 32 Geräte je Eintrag.** Weitere Knoten werden ignoriert, mit einer Warnung im Log. Das Löschen
  von Geräten entfernter Knoten schafft Platz.

## Probleme melden

In der Diagnosedatei (Drei-Punkte-Menü des Eintrags → Diagnose herunterladen) stammt der Teil `data` von
MeshCanopy und enthält weder Token noch Adressen, Namen oder IDs. Home Assistant ergänzt allgemeine Angaben zur
Installation, etwa andere eigene Integrationen. Logs und die Ausgabe von `tenda_probe.py` können Knotennamen und lokale Adressen enthalten:
ersetzen.

## Datenschutz

Risiken und Empfehlungen zum Token: [../../SECURITY.de.md](../../SECURITY.de.md).

- Der Token liegt wie bei anderen Integrationen unverschlüsselt in `/config/.storage` und damit auch in
  Home-Assistant-Backups.
- Seriennummern werden direkt beim Einlesen gehasht und erscheinen weder in Entitäten noch in Logs im
  Klartext. Kennungen von Geräten und Entitäten aus der Registry nicht veröffentlichen
  ([Grund](hardening_v1.1.md#restrisiken)). Die `.env` nicht nach Home Assistant kopieren.

## Quellen

- Protokoll: <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md; dort am Mesh5 ermittelt)
- Eigene Tests am MW12, Firmware V1.0.0.44(13433), 2027-01-01
- HACS, benutzerdefinierte Repositories: <https://www.hacs.xyz/docs/faq/custom_repositories/>
- Home Assistant, Ablage eigener Integrationen:
  <https://developers.home-assistant.io/docs/creating_integration_file_structure/>
