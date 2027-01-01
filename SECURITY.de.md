# Sicherheit (v1.1, 2027-01-01)

[English](SECURITY.md) | Deutsch

Gilt für MeshCanopy ab 0.3.0: Integration `meshcanopy` und `tools/tenda_probe.py`. Getroffene
Schutzmaßnahmen und Restrisiken im Detail: [docs/de/hardening_v1.1.md](docs/de/hardening_v1.1.md).

## Der Login-Token ist ein Sicherheitsproblem

Der Token besteht aus 32 Hex-Zeichen, die die Tenda-App beim lokalen Login sendet. Die Schwäche liegt
im Protokoll des Routers, dieses Projekt kann sie nur eingrenzen.

| Punkt | Stand | Grundlage |
|---|---|---|
| Übertragung im Klartext über TCP 9000 | Gilt für die Tenda-App und diese Integration, hier bei jeder Abfrage (alle 60 s) | `PROTOCOL.md` (Mesh5) [1], eigener Code |
| Kein Nachweis der Router-Identität | Wer unter der Adresse antwortet, erhält den Token | eigener Code |
| Wiederverwendbar | Derselbe Token wird bei jeder Abfrage akzeptiert | am MW12 beobachtet |
| Womöglich aus dem Passwort abgeleitet | Unbestätigt. 32 Hex-Zeichen sind die Länge eines MD5-Hashs. Ist der Token ein Hash des Passworts, kann sein Besitzer das Passwort offline erraten | Annahme |
| Mehr als Lesezugriff | Anzunehmen, aber nicht geprüft, siehe unten | `PROTOCOL.md` [1] |
| Speicherung in Home Assistant | Unverschlüsselt in `/config/.storage`, damit auch in Backups | Ablage von Home Assistant |
| Mitschnitte | Jede Capture-Datei eines Logins enthält den Token | eigenes Werkzeug |
| Gültigkeitsdauer | Unbekannt. Kann sich nach einem Firmware-Update ändern | README [1] |
| Widerruf | Unbekannt. Ob Passwortwechsel, Abmelden in der App oder Zurücksetzen alte Tokens ungültig macht, wurde nicht geprüft | – |

### Was der Token erlaubt

`PROTOCOL.md` beruht auf Mitschnitten am Modell **Mesh5** und der zerlegten Tenda-App, nicht auf dem MW12.
Die Befehlsliste dort enthält neben Lesebefehlen auch Schreibbefehle für die Kindersicherung
(`SetTimeGrp`, `SetUsrGrp`, `SetFmlyGrp`) und `GetMeshIdInfo` (Mesh-ID und Schlüssel). Der Autor
schreibt zugleich, dass Schreibbefehle nicht Teil seines Werkzeugs sind. Belegt ist also, dass die App
solche Befehle kennt, **nicht**, dass jemand sie mit einem mitgeschnittenen Token ausgeführt hat.
Ein getrenntes Recht nur zum Lesen ist nicht dokumentiert.

Deshalb den Token wie ein Administratorpasswort behandeln. Dass diese Integration nur liest, schützt
nicht vor anderen, die den Token besitzen.

## Bedrohungsmodell

| Angreifer | Möglicher Schaden | Schutz |
|---|---|---|
| Gerät im LAN, das mitliest oder die Router-Adresse übernimmt | Token abgreifen | Nur durch ein vertrauenswürdiges Netz. Die Software kann es nicht verhindern |
| Falsche Gegenstelle durch Tippfehler oder DNS | Token abgreifen | Nur wörtliche lokale IP-Adressen erlaubt |
| Manipulierte Router-Antworten | Home Assistant blockieren oder mit Geräten fluten, falsche Werte | Gesamtfrist, Obergrenzen, Textbereinigung. Falsche Werte bleiben möglich |
| Zugriff auf Backup, `.storage`, `.env` oder Mitschnitt | Token auslesen | Zugriffsrechte, verschlüsselte Backups, Löschen |

Nicht betrachtet: Angreifer, die Home Assistant, den Router oder die Tenda-Cloud bereits kontrollieren.

## Empfehlungen

1. Für die Tenda-App ein langes Passwort verwenden, das sonst nirgends gilt. Ist der Token daraus
   abgeleitet, gefährdet ein abgeflossener Token dann kein anderes Konto.
2. TCP 9000 nie ins Internet weiterleiten. Fernzugriff nur über ein VPN.
3. Fremde und unsichere Geräte nicht ins selbe Netz lassen. Im Bridge-Modus bietet das Mesh laut
   App-Anleitung kein Gastnetz, siehe [wiki/tenda-doku.md](wiki/tenda-doku.md).
4. Dem Hauptknoten eine feste IP-Adresse geben.
5. Home-Assistant-Backups verschlüsseln und nicht ungeschützt ablegen.
6. Mitschnitte nach dem Auslesen löschen, auch auf dem Handy und in Cloud-Ordnern.
7. `.env` mit Modus 0600 halten und löschen, wenn sie nicht mehr gebraucht wird.
8. Fordert Home Assistant unerwartet einen neuen Token an, erst prüfen, ob unter der Adresse wirklich
   der Router antwortet.
9. Keine sicherheitsrelevanten Automationen auf diese Messwerte stützen.

**Token abgeflossen?** Ein gesicherter Weg zum Widerruf ist nicht bekannt. Naheliegend, aber ungeprüft:
Tenda-Passwort ändern, in der App neu anmelden, neu mitschneiden. Danach mit dem **alten** Token testen
(`python3 tools/tenda_probe.py probe <IP>`): Erst `router rejected the login token` zeigt, dass der Router
ihn ablehnt.

## Schwachstelle melden

- Auf GitHub: Reiter [Security](https://github.com/sprobst76/MeshCanopy/security) → „Report a vulnerability“, falls
  die Schaltfläche vorhanden ist.
- Sonst ein Issue **ohne** technische Details eröffnen und um einen vertraulichen Kontaktweg bitten.
- Hilfreich: Version, Firmware, Auswirkung, Schritte mit erfundenen Daten.
- Niemals beilegen: Tokens, Mitschnitte, `.env`, Seriennummern, MAC-Adressen, `.storage`-Dateien.

Eine Reaktionszeit wird nicht zugesagt. Schwachstellen der Router-Firmware bitte an Tenda melden.

## Quellen

1. Protokollbeschreibung und README: <https://github.com/nedobylskiy/tenda-nova-cli> (abgerufen 2027-01-01)
2. GitHub, vertrauliche Meldungen:
   <https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability>
3. Eigener Quellcode und Beobachtungen am MW12, Firmware V1.0.0.44(13433)
4. MD5 (128 Bit): RFC 1321
