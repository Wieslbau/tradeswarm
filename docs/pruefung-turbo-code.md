# Prüfung der hochgeladenen Turbo-Dateien

Stand: 07.12.2026. Untersucht wurden die acht separat hochgeladenen Python-Dateien `config.py`, `exec_api.py`, `risk.py`, `sinks.py`, `state.py`, `supervisor.py`, `web.py` und `__init__.py`. Sie gehören laut Kontext zu einem separaten Ausführungsstack und sind **nicht** der Simulator in diesem Repository. Es wurde kein VPS aufgerufen, kein Broker kontaktiert und nichts installiert. Der tatsächlich laufende Code, seine Konfiguration, die MT5-Bridge und die Website/Pipeline sind damit nicht verifiziert.

**Ergebnis: nicht für Echtgeld freigeben und nicht ungeprüft an den Simulator anbinden.** Ein Dry-Run ist der Default, aber eine Konfiguration mit `TRADE_SWARM_LIVE=true` und passenden Zugangsdaten kann echte Aufträge erreichen. Die folgenden Befunde beziehen sich auf die hochgeladenen Dateien, nicht zwingend auf den laufenden Server.

## Wesentliche Befunde

1. **Orderrisiko wird nicht aus dem Auftrag berechnet.** `risk.gate()` vergleicht den mitgelieferten Prozentwert mit dem Limit, erhält aber weder Stückzahl noch Einstiegskurs noch Stop-Loss. Daher belegt ein akzeptierter Wert keine tatsächlich begrenzte Verlusthöhe. `side` wird im Gate nicht validiert; in `exec_api.py` wird jeder nicht mit „l“ beginnende Wert als Short interpretiert.
2. **Kein verlässlicher Tagesverlust-Stopp.** `/api/position/close` nimmt PnL vom Aufrufer entgegen; eine Anbindung an bestätigte Broker-Fills ist in den Dateien nicht vorhanden. Zudem erfolgen das Schließen und die PnL-Buchung in separaten SQLite-Transaktionen. Ein Fehler dazwischen kann das Ergebnis dauerhaft auslassen. UTC-Tag und eine passende, verlässliche Equity-Basis müssen ebenfalls bewusst definiert werden.
3. **Unpassende Equity-Quelle.** `_server_equity()` fragt Hyperliquid ab, auch wenn der Signal-Sink MT5 ist. Bei fehlendem Wert wird die vom Aufrufer mitgelieferte Equity verwendet. Für einen sicheren Betrieb muss die aktuelle und vertrauenswürdige Kontobasis zum jeweiligen Sink gehören; andernfalls muss die Order abgelehnt werden.
4. **Orderzustand und tatsächliche Ausführung sind nicht zuverlässig abgeglichen.** Nach `sink.send()` legt `signal()` standardmäßig einen offenen Datensatz an, auch wenn das Ergebnis `ok=false` meldet. Ein Erfolg auf HTTP-/API-Ebene ist kein Beweis für einen Fill. MT5-Adapter und Hyperliquid müssen anhand ihrer realen Antwortformate einschließlich Teilfills, Fehlern und nachträglicher Synchronisierung getestet werden. In `MT5BridgeSink` ist die Bridge-API laut Kommentar noch anzupassen; ein mögliches Dry-Run-Feld der Bridge wird bei erfolgreicher Antwort nicht ausgewertet.
5. **Risikolimits und Not-Aus sind nicht atomar mit der Orderfreigabe.** Gleichzeitige Anfragen können denselben Zustand prüfen, bevor Positionen eingetragen werden. Ein ausgelöster Not-Aus kann während einer bereits laufenden Anfrage eintreffen. Für reale Orders braucht es serialisierte Freigaben, robuste Reservierungen und Wiederanlauf-/Abgleichlogik.
6. **Cockpit-Not-Aus benötigt Schutz.** `exec_api.py` schützt mutierende API-Routen bei gesetztem Secret; `web.py` bietet dagegen eigene Routen zum Setzen und Lösen des Not-Aus ohne eigene Authentifizierung oder CSRF-Schutz. Ob ein vorgeschalteter Proxy diese schützt, ist hier nicht geprüft. Der Status-Endpunkt der Execution-API hat ebenfalls keine eigene Authentifizierung und enthält Zustandsinformationen.
7. **Whitelist ist nur voreingestellt, nicht fest erzwungen.** Default ist BTC, die Umgebungsvariable kann andere Symbole zulassen. Ob BTC-only tatsächlich gewünscht ist, muss bestätigt und dann auf allen beteiligten Ebenen getestet werden.
8. **Tests und MT5-Bridge fehlen.** Der hochgeladene Ausschnitt enthält weder die MT5-Bridge-Implementierung noch deren API-Vertrag, Integrations-Tests oder die Pipeline-Website. Die gemeldeten Patch-Tests und der aktive VPS-Stand können hiermit nicht überprüft werden.

## Ergänzung: Compose und Hyperliquid-Bridge

Zusätzlich wurden `docker-compose.yml`, `hyperliquid_bridge.py`, `config-2.py`, `main.py` und `requirements.txt` geprüft. Sie zeigen eine eigenständige Hyperliquid-Bridge mit eigener Signalerzeugung und eigenem Orderpfad neben Turbo. Deshalb schützen Turbo-Dry-Run und Turbo-Risikogate **nicht automatisch** den separaten Bridge-Orderpfad. Die vorgelegte Compose-Datei setzt Turbo und MT5-Bridge auf Dry-Run; die aktive Konfiguration und der Zustand des VPS wurden nicht verifiziert.

- **BTC-only nicht durch die Symbol-Map gewährleistet:** `load_config()` ergänzt eine bereitgestellte `symbol_map` um die Standardzuordnung statt sie zu ersetzen. Auch eine Datei mit nur BTC entfernt ETH und andere Standard-Zuordnungen nicht. Dies wurde mit einer temporären Konfiguration reproduziert. Ein leerer oder BTC-only Vault bzw. weitere Prüfungen können die tatsächlichen Signale einschränken, beweisen aber keine harte Whitelist.
- **Konfigurations-API kann Dry-Run umschalten:** Die authentifizierte Route `/api/config` darf `dry_run` ändern. Sie speichert die gesamte Laufzeitkonfiguration in `config.json`; dabei kann sie auch den aus der Umgebung geladenen Bridge-Schlüssel sowie gegebenenfalls den konfigurierten Private Key im Klartext persistieren. Es ist nicht geprüft, ob diese Route auf dem VPS aufgerufen wurde oder die Datei dort Geheimnisse enthält. Schlüssel aus Dateien/Logs fernhalten und falls betroffen rotieren.
- **Schutzorders nicht garantiert:** Die Bridge eröffnet zunächst eine Market-Position und setzt SL/TP anschließend separat. Falls die Trigger-Orders fehlschlagen, wird nur ein Fehler protokolliert; eine Position kann ohne Schutz verbleiben. Erfolg und Umfang der Trigger müssen anhand der Brokerantworten bestätigt und Fehler durch eine geprüfte Notfallstrategie behandelt werden.
- **Kontostand und Positionsdaten können veralten:** Bei gescheitertem Konto-Poll bleibt der letzte Zustand erhalten; das Gate prüft dessen Alter nicht. Positionen werden bei jedem Poll aus Brokerdaten neu aufgebaut, wobei lokale Genom-Metadaten nicht übernommen werden. Das kann insbesondere die Cooldown-Erkennung nach einem Exit beeinträchtigen.
- **Netzwerk und Schnittstellen:** In der gelieferten Compose-Datei ist die Website an allen Host-Adressen gebunden; die übrigen genannten Ports sind auf Host-Loopback veröffentlicht. Der Schutz durch nginx und Firewall ist ohne deren Konfiguration und Laufzeitprüfung nicht beurteilbar. MT5 läuft laut Compose in einem Wine-basierten Container; die Bridge-Implementierung fehlt weiterhin.
- Die Compose-Datei enthält für den HL-Healthcheck keinen fest eingebetteten hexadezimalen Schlüssel mehr, sondern liest ihn aus einer Umgebungsvariable. Das sagt nichts über eine erfolgte Rotation oder darüber aus, was tatsächlich auf dem VPS läuft. Der Healthcheck übermittelt den Wert in einer URL; Header oder ein nicht sensitiver Health-Endpunkt wären vorzuziehen.
- `config-2.py` und `main.py` beschreiben offenbar ein zusätzliches Lab; das von `main.py` importierte Modul `api.web` und die übrigen Lab-Dateien fehlen. Funktion und Verbindung zur Pipeline sind nicht nachvollziehbar.


## Ergänzung: IAHTS-Dateien und fehlende MT5-Bridge

Die zusätzlich eingereichten Dateien `check_windows.py`, `README.md` und `requirements-2.txt` beschreiben ein weiteres System namens IAHTS, nicht die fehlende MT5-Bridge. Sie enthalten nicht den IAHTS-Anwendungscode oder eine MT5-Implementierung; die in der README genannten Funktionen können damit nicht geprüft oder integriert werden. Das Windows-Diagnoseskript gibt einen Teil eines API-Schlüssels aus und ruft laut Code einen externen Datendienst auf. Es wurde hier nicht ausgeführt; seine Ausgabe sollte vor einer Weitergabe vollständig auf Geheimnisse geprüft werden.

Der frühere Prüfbericht nennt für die Bridge den Pfad `/opt/tradeswarm/mt5_bridge` auf dem VPS. Ob dieser Ordner oder der Container noch vorhanden ist, wurde nicht geprüft. Falls sie nicht mehr vorhanden ist, muss eine neue Bridge anhand eines konkreten API-Vertrags entwickelt werden; der Simulator sendet derzeit keine Orders.

## Kleine isolierte Nachprüfung

Mit temporärer SQLite-Datenbank und ohne Netzwerk/Broker wurde bestätigt:

- Bei BTC-Whitelist wird ETH vom Gate abgelehnt.
- Ein ungültiger Seitenwert wird vom Gate dennoch akzeptiert.
- Wird die PnL-Buchung nach dem Positions-Update künstlich unterbrochen, bleibt die Position geschlossen, während das Tages-PnL unverändert ist.

Dies sind gezielte Reproduktionen, kein vollständiger Test oder Audit des Gesamtsystems.

## Voraussetzungen für eine spätere Integration

- Zuerst den tatsächlichen Versionsstand der laufenden Services und die Bridge-Verträge ohne Zugangsdaten bereitstellen; Separatheit von Simulator und Ausführung erhalten.
- Zugangsschutz, Geheimnisrotation und Netzwerkzugriff überprüfen; keine Zugangsdaten in Repository, Logs oder Chat ablegen.
- Orderannahme, Broker-Bestätigung, Fills und PnL sauber unterscheiden und mit Brokerdaten abgleichen. Risiko und Stop-Loss aus bestätigten, aktuellen Daten berechnen; bei unbekanntem Zustand ablehnen.
- Gleichzeitige Signale, Fehler nach Orderversand, Not-Aus, Neustarts, Datenalter und Verlustlimit mit isolierten Tests und anschließend auf einem Demokonto prüfen.
- Keine Aktivierung des Live-Modus durch Installation oder Neustart; zunächst nur Dry-Run/Demo. Echtgeld erst nach separater ausdrücklicher Entscheidung und nachweislich geschlossenen Sicherheitslücken.
