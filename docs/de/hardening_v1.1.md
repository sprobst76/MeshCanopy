# Hardening (v1.1, 2027-01-01)

[English](../en/hardening_v1.1.md) | Deutsch

Gilt für MeshCanopy 0.3.0: Integration `meshcanopy` und `tools/tenda_probe.py` (CLI). Beide nutzen denselben
Protokollcode in `custom_components/meshcanopy/drivers/`.

## Ausgangslage

Das lokale Protokoll auf TCP-Port 9000 ist unverschlüsselt, und der Router weist sich gegenüber dem
Client nicht aus. Daraus folgt:

- Was unter der eingetragenen Adresse antwortet, erhält den Login-Token im Klartext.
- Jede Antwort ist eine nicht vertrauenswürdige Eingabe.
- Der Token ist ein Zugangsdatum. Die Protokolldokumentation von `tenda-nova-cli` (Mesh5) führt in
  der Befehlsliste der App auch Schreibbefehle auf. Ob der Token sie zulässt, ist dort nicht belegt
  und am MW12 nicht geprüft. Vorsorglich gilt er als Vollzugriff ([SECURITY.de.md](../../SECURITY.de.md)).

Betrachtete Angreifer: ein fremdes oder übernommenes Gerät im LAN, jemand mit Einfluss auf die
Namensauflösung, ein anderer lokaler Benutzer auf dem Rechner mit der `.env`. Wer Home Assistant
oder den Router selbst kontrolliert, liegt außerhalb dieses Modells.

## Schutzmaßnahmen

| Schwere | Risiko | Maßnahme |
|---|---|---|
| Hoch | Ein Tippfehler oder eine fremde DNS-Antwort sendet den Token ins Internet. | Nur wörtliche IP-Adressen aus lokalen Netzen, geprüft direkt vor dem Verbindungsaufbau. |
| Mittel | Eine Gegenstelle, die einzelne Bytes tröpfelt, blockiert einen Worker-Thread von Home Assistant. | Fristen für eine ganze Antwort (5 s) und eine ganze Abfrage (15 s), nicht je Leseoperation. |
| Mittel | Antworten legen beliebig viele Geräte in Home Assistant an, auf einmal oder über viele Abfragen verteilt. | Höchstens 32 Knoten und 32 Nachbarn je Knoten, sonst wird die Antwort verworfen. Höchstens 32 Geräte je Eintrag; weitere neue Knoten werden ignoriert und protokolliert. |
| Mittel | Steuerzeichen in Texten des Routers manipulieren Terminal oder Log. | Nicht druckbare Zeichen werden aus Name, Modell, Firmware und IP entfernt und die Texte auf 64 Zeichen begrenzt. |
| Mittel | Das Schreiben der `.env` folgt einem symbolischen Link oder zerstört bei einem Abbruch andere Einträge. | Links werden abgelehnt. Geschrieben wird in eine neue Datei mit Modus 0600, die die alte atomar ersetzt. `.env.*` steht in `.gitignore`. |
| Mittel | Nach einem Tokenwechsel übernimmt ein anderes Mesh einen bestehenden Eintrag. | Erneute Anmeldung und Neukonfiguration akzeptieren nur denselben Hauptknoten. |
| Niedrig | Ein Knoten heißt wie seine Seriennummer, die dann in Home Assistant oder im CLI erscheint. | Ein solcher Name wird verworfen. Diese Prüfung erfasst **nur Namen**; Modell, Firmware und IP erscheinen wie gemeldet. |
| Niedrig | Eine fehlerhafte Antwort gilt als Erfolg. | Eine Antwort ohne Status, mit falscher Sequenznummer, zu einem anderen Befehl oder eine abgeschnittene ergibt einen Protokollfehler. Felder mit falschem Typ gelten als fehlend. |
| Niedrig | Fehlermeldungen enthalten Bytes der Antwort. | Die Meldungen des Treibers sind feste Texte, höchstens mit dem Zahlenwert des Status oder dem Fehlertext des Systems. Das gilt für Integration und CLI. |
| Vorsorge | Ein Schreibbefehl wird versehentlich gesendet. | Feste Liste erlaubter Befehle (`READ_COMMANDS`) an der Stelle, die Anfragen sendet. |
| Vorsorge | Eine Diagnosedatei in einem öffentlichen Issue verrät Details des Netzes. | Positivliste: Treiber, Version, Fehlerklasse und je nummeriertem Knoten Zustand, Modell, Firmware, Client-Zahlen und Signale. Kein Token, keine Adresse, kein Name, keine ID, kein Titel. |

### Erlaubte Adressen

`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `fc00::/7`, `fe80::/10` sowie
Loopback (für Tests und Tunnel). Die Bereiche stehen ausdrücklich im Code, weil `is_private` in
Python auch Netze umfasst, die keine LANs sind.

Hostnamen sind bewusst ausgeschlossen: Wer die Auflösung kontrolliert, bestimmt das Ziel des Tokens.
Am besten erhält der Hauptknoten eine feste Adresse.

### Weitere Eigenschaften

- Die Größe einer Antwort ist durch das 16-Bit-Längenfeld auf 64 KiB begrenzt.
- Token und Seriennummern stehen nicht in Ausnahmen, Logs oder `repr` der Knotendaten. Formulare senden nie
  einen Token an den Browser zurück.
- Das CLI nimmt Tokens nur aus der Umgebung oder der `.env`, nie als Argument, und gibt sie nicht aus.

## Restrisiken

1. **Mitlesen und Nachahmen im LAN.** Wer den Verkehr mitliest oder die Adresse des Hauptknotens
   übernimmt (ARP-Spoofing, neue DHCP-Vergabe), erhält den Token. Der Client kann das nicht
   verhindern, weil das Protokoll keine Prüfung des Routers vorsieht.
2. **Erneute Anmeldung als Köder.** Ein falscher Router kann den Token ablehnen. Home Assistant fragt
   dann nach einem neuen, der ebenfalls dort landet. Vor der Eingabe prüfen, ob unter der Adresse
   wirklich der Router antwortet.
3. **Token im Klartext gespeichert.** Home Assistant speichert ihn unverschlüsselt in `.storage`, er
   steckt also auch in Backups. Für die `.env` gilt dasselbe. Eine von Hand angelegte `.env` sollte
   Modus 0600 haben, das CLI prüft das beim Lesen nicht. Unter Windows bieten Dateimodi diesen Schutz nicht.
4. **Die Knoten-ID ist ein Hash, kein Geheimnis.** Geräte- und Entitätskennungen enthalten einen gekürzten
   SHA-256-Hash der Seriennummer ohne geheimen Schlüssel. Wer das Format der Seriennummern kennt, kann
   Kandidaten durchprobieren und die richtige erkennen. Deshalb diese Kennungen nicht veröffentlichen; die
   Diagnosedatei enthält sie nicht.
5. **Nur die Software liest nur.** Die Befehlsliste schützt vor Fehlern in diesem Projekt, nicht vor
   jemandem, der den Token besitzt.
6. **Gefälschte Messwerte.** Ein falscher Router kann plausible Werte liefern und bis zur Grenze von 32
   erfundene Geräte anlegen. Kennt er die Seriennummer, kann er auch die ID des Hauptknotens nachahmen.
   Sicherheitsrelevante Automationen sollten nicht an diesen Daten hängen.
7. **Mitschnitte.** Eine Capture-Datei enthält den Token und sollte nach dem Auslesen gelöscht werden.

## Prüfung

Automatische Tests decken Adressprüfung, Fristen, Obergrenzen, Textbereinigung, Befehlsliste, Diagnose und
das Schreiben der `.env` ab. Ein Test verändert gültige Antworten 20.000-mal zufällig (fester
Startwert) und prüft, dass nur die eigenen Fehlertypen auftreten. Die CI durchsucht das Repository zusätzlich
nach Geheimnissen.

```
uv run pytest
uv run ruff check
```

## Quellen

- Protokoll und Befehlsliste: <https://github.com/nedobylskiy/tenda-nova-cli> (`PROTOCOL.md`)
- Protobuf-Kodierung: <https://protobuf.dev/programming-guides/encoding/>
- Private Adressbereiche: RFC 1918, RFC 4193 (IPv6 ULA), RFC 3927 und RFC 4291 (Link-Local)
- Python: <https://docs.python.org/3/library/ipaddress.html>,
  <https://docs.python.org/3/library/tempfile.html>
- Quelltext und Tests dieses Repositorys
