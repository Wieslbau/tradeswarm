# TradeSwarm 🐝

Ein **experimenteller Trading-Simulator**, der sechs einfache Strategien auf künstlich erzeugten Kursen vergleicht. Dieses Projekt wurde als Prototyp angelegt: Im ursprünglichen Repository stand lediglich der Titel „tradeswarm“, es gab keine vorhandene Strategie-Datei oder Spezifikation zur Analyse.

> **Wichtig:** Keine echten Kurse, kein Broker, kein Handel mit echtem Geld und keine Anlageberatung. Gute Simulationsergebnisse sind kein Nachweis für eine profitable Strategie. Die Werte gehen beim Neustart verloren.

## Start

Voraussetzung: Python 3.10 oder neuer; keine zusätzlichen Pakete notwendig.

```bash
python3 -m tradeswarm
```

Danach im Browser **http://127.0.0.1:8000** öffnen. Startkapital gilt **pro Agent**. Standardmäßig startet die Simulation sofort, das Dashboard kann sie pausieren, fortsetzen, zurücksetzen und die Geschwindigkeit ändern.

```bash
python3 -m tradeswarm --capital 5000 --seed 42 --port 8000
python3 -m tradeswarm --demo --ticks 500 --seed 42
python3 -m unittest discover -s tests -v
```

Mit `--help` sind alle Optionen sichtbar. Die Anwendung bindet standardmäßig nur an localhost. `--host 0.0.0.0` nur in einer vertrauenswürdigen Umgebung verwenden: Es gibt **keine Authentifizierung** und alle Besucher können die Simulation steuern.

## Ubuntu und Docker

Mit installiertem Docker und dem Docker-Compose-Plugin im Projektverzeichnis:

```bash
docker compose up --build -d
```

Das Dashboard ist auf dem Ubuntu-Rechner unter **http://127.0.0.1:8000** erreichbar. Der Port ist absichtlich nur auf dessen localhost veröffentlicht, da das Dashboard keine Anmeldung hat. Läuft Ubuntu auf einem entfernten Rechner, kann der Zugriff z. B. über einen SSH-Tunnel erfolgen:

```bash
# Auf dem eigenen Rechner ausführen (Benutzer und Host ersetzen):
ssh -L 8000:127.0.0.1:8000 benutzer@ubuntu-host
```

Anschließend lokal http://127.0.0.1:8000 öffnen. SSH-Zugriff muss auf dem Ubuntu-Rechner bereits eingerichtet sein. `docker compose logs -f` zeigt die Ausgabe; `docker compose down` beendet und entfernt den Container. Die Simulation läuft nur im Speicher, ihre Daten gehen dabei verloren. Falls Port 8000 bereits belegt ist, kann in `compose.yaml` der Host-Port links geändert werden, z. B. `127.0.0.1:8080:8000`.

**Der Simulator ist nicht mit MT5 verbunden** und kann weder echte Kurse abrufen noch Orders aufgeben. Für den laut Prüfbericht vorhandenen Ubuntu-MT5-Container gibt es eine separate, ausschließlich lesende [MT5-Statusbrücke](docs/mt5-server.md). Sie wurde nur mit einem Fake-Client getestet, nicht auf dem VPS. Eine Order-Anbindung ist damit ausdrücklich noch nicht implementiert.

## Funktionsweise und Grenzen

- Der Markt erzeugt synthetische Kurse per Zufallsmodell. Es gibt keine historischen Kurse oder Vorhersagen.
- Momentum, Mean Reversion, Trend Follower, RSI und eine Zufalls-Baseline handeln unabhängig. Ein sechster Agent reagiert auf mindestens zwei gleichgerichtete Signale im selben Tick. Die Baseline stimmt dabei ebenfalls mit ab.
- Jeder Agent startet mit eigenem Kapital. Käufe und Verkäufe berücksichtigen jeweils 0,1 % Gebühr; die Gewinnquote zählt profitable **Verkäufe nach Gebühren**. Offene Positionen zählen noch nicht zur Gewinnquote.
- Es gibt keine Liquiditäts-, Slippage-, Steuer-, Risikolimit- oder Marktausfallmodelle. Die Kurse und Portfolios existieren nur im Arbeitsspeicher. Vergangene Handelslisten und Charts sind begrenzt.
- Fester Seed und Tick-Zahl machen Headless-Läufe reproduzierbar. Das ist eine Demonstration, kein belastbarer Backtest.

## Prüfung des externen Trading-Stacks

Die Prüfung der separat bereitgestellten Turbo- und Bridge-Dateien steht in [docs/pruefung-turbo-code.md](docs/pruefung-turbo-code.md). Der externe Stack ist nicht mit diesem Simulator verbunden; seine Live- und Risikofunktionen sind nicht für Echtgeld freigegeben.

## Sinnvolle nächste Verbesserungen

1. Eine konkrete Strategie-Datei oder Anforderungen bereitstellen und darauf aufbauend die eigentlichen Ideen prüfen.
2. Datenimport mit Quellenangaben, Zeitstempeln und Qualitätsprüfung ergänzen; echte historische Daten getrennt von Trainingsdaten testen.
3. Risikobegrenzungen, realistische Handelskosten und Auswertungen wie Drawdown und Benchmark implementieren.
4. Speicherung, automatisierte Tests und bei Bedarf Zugriffsschutz ausbauen. Broker-Anbindung erst nach ausdrücklicher Prüfung und Freigabe erwägen.
