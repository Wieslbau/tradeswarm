# MT5-Statusbrücke für den Ubuntu-Server

Diese **erste, lesende Stufe** verbindet sich mit dem laut bereitgestellter Compose-Datei vorhandenen `mt5`-Container (`gmag11/metatrader5_vnc:2.3`) über dessen RPyC-Port 8001. Sie zeigt lediglich Verbindungsstatus und Kontoart (`demo`, `contest`, `real` oder `unknown`). Sie kann selbst **keine Orders erzeugen**, stoppt keine bestehenden Strategien und ist noch nicht mit Turbo oder dem Simulator-Dashboard gekoppelt. Sie ist kein Ersatz für den fehlenden `/order`-Adapter. Es werden keine Kontonummern, Kontostände oder Zugangsdaten zurückgegeben.

**Wichtig:** Unabhängige Prozesse, Expert Advisors und andere Bridges können weiterhin handeln, auch wenn diese Statusbrücke `orders_enabled: false` meldet. Die MT5-Initialisierung kann ein Terminal starten bzw. sich mit dessen bestehendem Konto verbinden. Für erste Tests ein dediziertes Demoterminal verwenden und aktive Orderpfade gesondert prüfen.

## Voraussetzungen

- Docker Compose auf dem Ubuntu-Server; dieses Repository liegt dort vor.
- Der MT5-Container läuft bereits und ist in einem Docker-Netz mit dem für ihn erreichbaren Namen `mt5` (alternativ Name mittels `MT5_RPC_HOST` konfigurieren). Das Zielimage muss den kompatiblen RPyC-Dienst auf Port 8001 bereitstellen. Die Kompatibilität mit dem tatsächlichen Server konnte hier nicht geprüft werden.
- Das Netzwerk darf nur vertrauenswürdige Container enthalten. **RPyC bietet weitreichenden Fernzugriff auf die Python-Umgebung des MT5-Containers**; die Statusbrücke begrenzt nur ihre eigene HTTP-API und macht den darunterliegenden RPyC-Dienst nicht sicher. Port 8001 nicht ins öffentliche Netz stellen. Netzwerksegmentierung, Zugriffskontrolle und eine separate Demoumgebung sind vorab zu prüfen.
- Die Status-API hat keine Authentifizierung und ist nur an `127.0.0.1:8084` des Hosts veröffentlicht; jeder lokale Benutzer und Container im gleichen Docker-Netz kann sie gegebenenfalls erreichen. Nicht ohne zusätzliche Absicherung ins Internet stellen.

## Start

Im Projektverzeichnis auf dem VPS zuerst nur die Netzwerknamen des bestehenden MT5-Containers anzeigen:

```bash
docker inspect --format '{{range $name, $v := .NetworkSettings.Networks}}{{println $name}}{{end}}' mt5
```

Einen passenden ausgegebenen Netzwerknamen einsetzen (keine Zugangsdaten). Bei mehreren Netzwerken das ausschließlich vertrauenswürdige MT5-Netz wählen:

```bash
export MT5_DOCKER_NETWORK='NETZWERKNAME_HIER_EINSETZEN'
docker compose -f compose.mt5-observer.yaml up --build -d
curl -s http://127.0.0.1:8084/api/status
```

Beispielantwort bei verbundenem Demokonto:

```json
{"status":"ok","terminal_connected":true,"account_mode":"demo","orders_enabled":false}
```

`terminal_connected: false` bedeutet, dass das Terminal nicht mit dem Broker verbunden ist. `account_mode: unknown` bedeutet, dass die Kontoart nicht ermittelt werden konnte. HTTP 503 zeigt eine nicht verfügbare MT5-Verbindung. `/health` prüft dagegen nur, ob der HTTP-Prozess lebt, **nicht** die MT5-Verbindung. Bei Fehlern helfen `docker compose -f compose.mt5-observer.yaml logs` und die Prüfung von Netzwerk, MT5-Container und RPyC-Kompatibilität. Zugangsdaten und Logs vor dem Teilen auf Geheimnisse prüfen.

Die Bridge nutzt ein eigenes Compose-Projekt und verändert den vorhandenen VPS-Stack nicht durch Compose. Ausschließlich die Statusbrücke beenden:

```bash
docker compose -f compose.mt5-observer.yaml down
```

Die Variable `MT5_DOCKER_NETWORK` muss auch beim `down`-Aufruf weiterhin gesetzt sein. Das Docker-Netz ist extern und wird nicht gelöscht. Keine produktiven Container durch diesen Befehl ersetzen oder neu starten.

## Grenzen und nächster Schritt

Hier wurden nur isolierte Tests mit einem Fake-MT5-Client durchgeführt; weder Docker-Build noch Verbindung zu deinem VPS, Broker oder Container waren in dieser Umgebung testbar. Für eine vollständige Bridge fehlen noch der konkrete API-Vertrag und Integrationstests mit dem bestehenden Stack. Eine schreibende Demo-Orderfunktion erfordert gesondert: Authentifizierung, echte Brokerzustands- und Fill-Abgleiche, atomare Risikogrenzen, Idempotenz, geprüfte Notfallbehandlung und explizite Freigabe. Derzeit existiert **kein Order-Endpunkt**.

Technischer Bezug für das Image und die MT5-Python-Schnittstelle: [gmag11/MetaTrader5-Docker](https://github.com/gmag11/MetaTrader5-Docker) und [lucas-campagna/mt5linux](https://github.com/lucas-campagna/mt5linux).
