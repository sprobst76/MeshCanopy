# Schwachstellen finden mit MeshCanopy (v0.4.0, 2027-01-01)

[English](../en/weak-spots_v0.4.0.md) | Deutsch

Gilt für MeshCanopy 0.4.0. Diese Anleitung zeigt, wie du Geräte und Stellen mit schwachem WLAN-Signal findest
und was du als Nächstes probieren kannst. Richte zuerst die Integration ein
([setup_v0.3.0.md](setup_v0.3.0.md)) oder nutze das Kommandozeilenwerkzeug, das kein Home Assistant braucht.

## Wo du nachsiehst

**In Home Assistant** hat jeder Knoten dafür zwei Sensoren:

| Sensor | Bedeutung |
|---|---|
| Schwache WLAN-Clients | Anzahl der WLAN-Geräte an diesem Knoten mit einem Signal von -75 dBm oder schlechter |
| Schwächstes WLAN-Signal | Niedrigstes Signal eines WLAN-Geräts an diesem Knoten, in dBm |

- Hat der Knoten WLAN-Geräte, aber keines davon meldet ein Signal, sind beide Sensoren "Unbekannt".
- Hat der Knoten keine WLAN-Geräte, steht "Schwache WLAN-Clients" auf 0 und "Schwächstes WLAN-Signal" auf
  "Unbekannt".
- Geräte ohne Messwert werden nicht als schwach gezählt.

**Auf der Kommandozeile** siehst du, welches Gerät es ist. Im Projektordner ausführen, mit dem Token in `.env`
(siehe [token-capture_v1.2.md](token-capture_v1.2.md)):

```
python3 tools/tenda_probe.py clients <IP>
```

Die Ausgabe listet die WLAN-Geräte mit Signal, Band und Knoten, das schwächste zuerst. Geräte ohne Messwert
stehen am Ende. Kabelgeräte werden nur gezählt.

## Was der Wert bedeutet

Die Signalstärke wird in dBm angegeben. Die Zahlen sind negativ, und näher an 0 ist stärker: -50 dBm ist besser
als -80 dBm.

Der Router meldet einen Wert je WLAN-Gerät. **Es ist nicht bestätigt, wer ihn misst** (der Knoten oder das
Gerät) und wie oft der Router ihn aktualisiert. Behandle ihn als Anhaltspunkt, nicht als Messung.

## Was als schwach gilt

MeshCanopy zählt ein Signal von **-75 dBm oder schlechter** als schwach. Diese Schwelle ist unsere eigene
Empfehlung, abgeleitet aus den folgenden veröffentlichten Werten; sie ist keine Norm.

| Signal | Aussage | Quelle |
|---|---|---|
| -67 dBm | "Very Good", Sprache und Videostreaming | [1] |
| -70 dBm | "Okay", E-Mail und Web | [1] |
| -80 dBm | "Not Good" | [1] |
| -90 dBm | "Unusable" | [1] |
| -70 dBm | iPhone und iPad suchen unterhalb dieses Werts einen besseren Zugangspunkt | [2] |
| -75 dBm | Der Mac sucht unterhalb dieses Werts einen besseren Zugangspunkt | [2] |

Begründung (unsere eigene): Bei -75 dBm würden diese Apple-Geräte bereits nach einem besseren Knoten suchen.
Ein Gerät, das dort bleibt, hat vermutlich keine bessere Wahl oder klebt an seinem Knoten. Für beide Bänder
gilt dieselbe Schwelle.

**Vorbehalt:** Beide Quellen beschreiben, was beim Endgerät ankommt. [1] nennt seine Stufen ausdrücklich nur
Empfehlungen. Misst stattdessen der Knoten das Gerät, gelten die Werte nur näherungsweise.

## Von der Beobachtung zum nächsten Schritt

Die Ursachen sind eigene Arbeitshypothesen, keine Diagnose. Ändere immer nur eine Sache und prüfe dann erneut.

| Beobachtung | Wahrscheinliche Ursache | Nächster Schritt |
|---|---|---|
| Ein Gerät ist dauerhaft schwach | Standort oder Antenne des Geräts | Gerät versetzen und vergleichen; ein anderes Gerät an derselben Stelle probieren |
| Mehrere Geräte an einem Knoten sind dauerhaft schwach | Lücke zwischen Knoten | Knoten versetzen; mit einem Gerät mehrere Stellen prüfen |
| Ein Gerät ist schwach, obwohl ein anderer Knoten näher ist | Das Gerät wechselt nicht | WLAN am Gerät aus- und einschalten, danach erneut prüfen |
| Schwach nur zu bestimmten Zeiten | Das Gerät bewegt sich, oder die Umgebung ändert sich | Verlauf beider Sensoren nach Tageszeit vergleichen |
| Signal gut, trotzdem langsam | Nicht das Signal | Mit `iperf3` messen; Router und Knoten anpingen |
| Funkreichweite zwischen zwei Knoten ist schwach | Nur wichtig, wenn der Knoten per Funk angebunden ist | Anbindungsart in der Tenda-App prüfen |

Um eine Stelle zu prüfen, bleib dort mit einem WLAN-Gerät, benutze es kurz, warte einige Minuten (unsere eigene
Empfehlung) und rufe dann `clients` erneut auf.

Für den längeren Blick helfen der Verlauf der Sensoren und die
[Statistikdiagramm-Karte](https://www.home-assistant.io/dashboards/statistics-graph/). Home Assistant löscht
Einzelzustände standardmäßig nach 10 Tagen und behält die Stundenstatistik [3].

## Grenzen

- **Nur verbundene Geräte.** Eine Stelle ohne Gerät wird nicht gemessen, und ein Gerät, das herausgefallen ist,
  erscheint nicht als schwach. Eine niedrige Anzahl beweist keine gute Abdeckung.
- **Momentaufnahme.** Home Assistant fragt alle 60 Sekunden ab, das Kommandozeilenwerkzeug einmal. Kurze
  Aussetzer zwischen zwei Abfragen fehlen. Die Clientliste kann Geräte enthalten, die nicht mehr erreichbar
  sind.
- **Bänder sind nicht vergleichbar.** 2,4 GHz und 5 GHz verhalten sich unterschiedlich, derselbe Wert bedeutet
  auf beiden nicht dasselbe. Die Knotensensoren zeigen das Band nicht; `clients` zeigt es.
- **Signal ist nicht Tempo.** Der Wert sagt nichts über Durchsatz, Störabstand, Kanalauslastung oder Probleme
  mit dem Internetanschluss.
- **Kein Backhaul-Weg.** Die Funkreichweite zwischen Knoten zeigt nur, wie gut sie sich hören, nicht welchen
  Weg die Daten nehmen.

## Datenschutz

- Die beiden Sensoren enthalten nur Zahlen je Knoten. Ihr Verlauf zeigt trotzdem, wann Geräte in der Nähe eines
  Knotens waren, und er ist Teil der Home-Assistant-Backups, wenn die Datenbank eingeschlossen ist.
- Die Ausgabe von `clients` enthält Gerätenamen, Knotennamen und bei Geräten ohne Namen lokale IP-Adressen.
  Nutze vor dem Weitergeben `--no-names`: Dann stehen Nummern statt Geräte- und Knotennamen da, und keine
  Adressen:

  ```
  python3 tools/tenda_probe.py clients <IP> --no-names
  ```

- Prüfe Screenshots von Dashboards vor dem Veröffentlichen auf Raum- und Gerätenamen.
- Mehr zum Token und zu Restrisiken: [../../SECURITY.de.md](../../SECURITY.de.md).

## Quellen

Abgerufen am 2027-01-01.

1. Signalstufen (früher MetaGeek), laut Seite nur Empfehlungen:
   <https://www.oscium.com/training/understanding-rssi/>
2. Apple, Schwellen für den Wechsel des Zugangspunkts: <https://support.apple.com/102002>
3. Home Assistant, Statistikdaten und Aufbewahrung:
   <https://contributors.home-assistant.io/data/reference/statistics/>,
   <https://www.home-assistant.io/integrations/recorder/>
