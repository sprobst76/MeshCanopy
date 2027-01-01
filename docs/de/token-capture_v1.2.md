# Login-Token mitschneiden und testen (v1.2, 2027-01-01)

[English](../en/token-capture_v1.2.md) | Deutsch

Gilt für MeshCanopy 0.3.0 und den Treiber für Tenda Nova. Einmal nötig, und erneut, wenn der Router den Token
ablehnt.

## Voraussetzungen

- Ein **Android**-Handy mit der App Tenda WiFi, im Mesh angemeldet. Ein Weg mit dem iPhone wurde nicht
  geprüft.
- Ein Computer im selben Netz mit **Python ab 3.12** (`python3 --version`, unter Windows `py --version`).
  Home Assistant ist darauf nicht nötig.
- Das vollständige Repository, weil das Werkzeug den Protokollcode der Integration nutzt:
  `git clone https://github.com/sprobst76/MeshCanopy.git`, oder auf GitHub „Code“ → „Download ZIP“ und
  entpacken.

Die Befehle unten im Projektordner ausführen. Unter Windows `py` statt `python3` schreiben. Das Werkzeug lief
bisher nur unter Linux.

## Mitschneiden

1. [PCAPdroid](https://emanuele-f.github.io/PCAPdroid/) auf dem Handy installieren. Mit dem WLAN zu Hause
   verbinden, ein VPN ausschalten.
2. Tenda-WiFi-App vollständig beenden (zwangsweise stoppen).
3. In PCAPdroid: Ausgabe „PCAP-Datei“, Ziel-App „Tenda WiFi“, Aufnahme starten.
   PCAPdroid nutzt dafür Androids VPN-Schnittstelle.
4. Tenda-App öffnen und warten, bis die Knotenübersicht da ist. Aufnahme stoppen.
5. Die Capture-Datei auf den Computer kopieren, dann:

   ```
   python3 tools/tenda_probe.py extract <datei>.pcap
   python3 tools/tenda_probe.py probe <IP>
   ```
6. Die Capture-Datei löschen, auch auf dem Handy: Sie enthält den Token und ggf. Kontodaten.

`<IP>` ist die Adresse des Hauptknotens.

Der Token ist ein Zugangsdatum, siehe [../../SECURITY.de.md](../../SECURITY.de.md). Er landet in `.env` im
Projektordner (Modus 600, per `.gitignore` ausgeschlossen) und wird vom Werkzeug nie ausgegeben. Die Ausgabe
von `probe` enthält Knotennamen und lokale IP-Adressen: vor dem Veröffentlichen ersetzen.

## Ergebnis deuten

| Ausgabe | Bedeutung |
|---|---|
| `token 2/2: accepted` und eine Knotenliste | Die Anmeldung funktioniert. Die Nummer zeigt, welcher Token der richtige ist |
| `router rejected the login token` bei allen Tokens | Neu mitschneiden |
| `connection failed: …` | Falsche Adresse, nicht der Hauptknoten oder keine rechtzeitige Antwort |
| `invalid response: …` | Dort antwortet etwas anderes, oder Modell oder Firmware werden nicht unterstützt |
| `no LOGIN frame with a 32-hex token in this capture` | Die App hat sich nicht lokal über TCP 9000 angemeldet oder nutzt ein anderes Format |

`python3 tools/tenda_probe.py hello <IP>` prüft ohne Token, ob das Gerät das Protokoll spricht
(`GET_STA: status=0`).

In der Knotenliste zählt `clients` die Mesh-Knoten nicht mit, und `rssi_5g=unknown` bedeutet, dass der Router
0 meldet.

## Quellen

- <https://github.com/nedobylskiy/tenda-nova-cli> (PROTOCOL.md, README; getestet am Mesh5)
- PCAPdroid, Ausgabearten: <https://emanuele-f.github.io/PCAPdroid/dump_modes>
- Eigener Test am MW12, Firmware V1.0.0.44(13433)
