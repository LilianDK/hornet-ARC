# hornet-ARC – Projektreferenzen

Kleiner Python-Microservice (FastAPI + SQLite) zum Erfassen, Durchsuchen, Bearbeiten und Exportieren von Projektreferenzen, mit Weboberfläche.

## Über hornet-ARC

- **Zweck:** Projektreferenzen an einer zentralen Stelle pflegen und kuratieren, also erfassen, bearbeiten und wiederfinden.
- **Suche:** einfache Stichwortsuche. Angezeigt werden nur Referenzen, die alle eingegebenen Begriffe enthalten. Eine semantische oder KI-gestützte Suche gibt es nicht.
- **Status:** Prototyp. Funktionen und gespeicherte Daten können sich noch ändern, ein dauerhaft stabiler Betrieb ist nicht zugesichert.
- **Betrieb und Informationssicherheit:** läuft auf interner Infrastruktur und fällt unter dieselben Informationssicherheitsfreigaben wie die übrigen internen Anwendungen. Eine Verbindung zu Public-Cloud-Diensten wie Copilot besteht nicht.

## Start (Windows, PowerShell)

```powershell
cd "D:\Programming Projects\hornet-ARC"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Der Browser öffnet sich automatisch. Die Adresse steht auch in der Konsole, z.B. `http://127.0.0.1:38471`.

Ist Port 38471 belegt, sucht der Dienst selbst den nächsten freien Port. Anderen Startport wählen: `python run.py --port 9000`. Browser nicht öffnen: `--no-browser`.

## Daten

Die Referenzen liegen in `data\referenzen.db` (SQLite, wird beim ersten Start angelegt). Für eine Sicherung diese Datei kopieren oder über die Oberfläche als JSON exportieren. Anderer Speicherort: Umgebungsvariable `HORNET_DB`.

## Start mit Docker

Benötigt Docker Desktop und ein kostenloses Docker-Konto: Die Basis-Images sind [Docker Hardened Images](https://docs.docker.com/dhi/) von `dhi.io` und brauchen eine Anmeldung.

```powershell
docker login dhi.io              # einmalig, mit der Docker-ID
docker compose up -d --build
```

Danach läuft hornet-ARC unter `http://localhost:38471`. Die Referenzen liegen im Docker-Volume `hornet-arc-data` und bleiben bei einem Neubau erhalten. `docker compose down` beendet den Dienst, `docker compose down -v` löscht **auch die Daten**.

- hornet-ARC hat keine Anmeldung. Der Port ist deshalb nur auf dem eigenen Rechner erreichbar. Für den Zugriff aus dem Netz `HORNET_BIND=0.0.0.0` setzen.
- Anderer Port auf dem Rechner: `HORNET_PORT=9000`
- Ohne Beispieldaten starten: `HORNET_DEMO=0`

Das Image enthält keine Shell und keinen Paketmanager und läuft als Benutzer 10001 ohne root-Rechte. `docker exec ... sh` funktioniert deshalb nicht, `docker exec ... python` schon. Ein eigener Ordner statt des Volumes muss unter `/data` für Benutzer 10001 beschreibbar sein.

Die GitHub Action `Docker-Image` baut und prüft das Image bei jedem Pull Request und veröffentlicht es erst nach dem Merge auf `main`. Das Secret `DOCKERHUB_TOKEN` dient dabei auch als Anmeldung für `dhi.io`. Pull Requests aus Forks haben darauf keinen Zugriff und werden übersprungen.

Der Container verwendet eine eigene Datenbank, nicht `data\referenzen.db`. Vorhandene Referenzen als JSON exportieren und per `/api/import` übernehmen.

## Lokales LLM anschließen

Zwei Funktionen nutzen ein lokal betriebenes LLM:

- **Dokument auslesen:** Im Formular „Neue Referenz“ eine PDF- oder Word-Datei (`.docx`) hochladen. Das LLM füllt die Felder vor, gespeichert wird erst nach Prüfung.
- **Live-Korrektur:** Beim Schreiben werden nach einer kurzen Pause Tipp- und Rechtschreibfehler geprüft. `Enter` übernimmt den Vorschlag, `Esc` verwirft ihn.

Angeschlossen wird jeder Server mit OpenAI-kompatibler Schnittstelle (`/v1/chat/completions`). Voreingestellt ist Ollama auf dem eigenen Rechner, ein Public-Cloud-Dienst ist nicht hinterlegt. Die Dokumentinhalte gehen an die eingestellte Adresse, deshalb dort nur einen freigegebenen internen Server eintragen.

| Variable | Bedeutung | Standard |
|---|---|---|
| `HORNET_LLM_URL` | Adresse des LLM-Servers, mit oder ohne `/v1` | `http://localhost:11434`, in Docker Compose `http://host.docker.internal:11434` |
| `HORNET_LLM_MODEL` | Modellname, wie ihn der Server unter `/v1/models` nennt | `gemma4` |
| `HORNET_LLM_API_KEY` | nur, wenn der Server einen Schlüssel verlangt | leer |
| `HORNET_LLM_TIMEOUT` | Wartezeit je Anfrage in Sekunden | `120` |
| `HORNET_LLM_VERIFY_TLS` | `0` prüft das Zertifikat nicht, nur bei selbstsignierten Zertifikaten im eigenen Netz | `1` |
| `HORNET_LLM` | `0` schaltet alle LLM-Funktionen ab | `1` |

Am einfachsten `.env.example` nach `.env` kopieren und dort anpassen. Die Datei gilt für `python run.py` und für Docker Compose. Danach hornet-ARC neu starten.

Übliche Adressen, wenn der LLM-Server auf demselben Rechner läuft:

| Server | `python run.py` | Docker Compose |
|---|---|---|
| Ollama | `http://localhost:11434` | `http://host.docker.internal:11434` |
| LM Studio | `http://localhost:1234` | `http://host.docker.internal:1234` |
| vLLM | `http://localhost:8000` | `http://host.docker.internal:8000` |

Im Container zeigt `localhost` auf den Container selbst, deshalb dort `host.docker.internal`. Unter Linux muss der LLM-Server dafür auch auf der Docker-Schnittstelle lauschen (Ollama: `OLLAMA_HOST=0.0.0.0`).

Beispiel Ollama:

```
ollama pull gemma4
ollama serve        # falls Ollama nicht schon als Dienst läuft
```

Das Kontextfenster des Modells sollte mindestens 16.000 Token fassen, sonst werden lange Dokumente abgeschnitten (Ollama: `OLLAMA_CONTEXT_LENGTH=16384`). Mit `OLLAMA_KEEP_ALIVE=30m` bleibt das Modell länger geladen, und Korrekturen kommen auch nach einer Pause schnell.

Ist kein LLM erreichbar, funktioniert alles andere normal weiter. Das Formular zeigt oben einen Hinweis mit der Ursache, prüfen lässt sich das auch unter `/api/llm-status`.

## Tracing mit Langfuse (optional)

Die LLM-Aufrufe (Live-Korrektur, Dokument-Auslesen, Vorladen) können an eine **selbst gehostete** Langfuse-Instanz gemeldet werden: Prompt, Antwort, Modell, Dauer, Token-Zahl und Fehler. Das Tracing ist aus, solange nicht alle drei Variablen gesetzt sind:

- `LANGFUSE_HOST`: Adresse der internen Langfuse-Instanz, z. B. `http://langfuse.intern:3000`
- `LANGFUSE_PUBLIC_KEY`: Public Key des Langfuse-Projekts (`pk-lf-…`)
- `LANGFUSE_SECRET_KEY`: Secret Key des Langfuse-Projekts (`sk-lf-…`)
- `LANGFUSE_RELEASE` (optional): Versionskennung, die an jedem Trace steht

Langfuse Cloud (`*.langfuse.com`) wird absichtlich nicht angesprochen, weil hornet-ARC keine Public-Cloud-Anbindung hat. Zeigt `LANGFUSE_HOST` dorthin, bleibt das Tracing aus. Die Traces enthalten die eingegebenen Texte und Dokumentinhalte. Die Langfuse-Instanz braucht deshalb dieselbe Informationssicherheitsfreigabe wie hornet-ARC. Fällt Langfuse aus, läuft hornet-ARC normal weiter.

## Design anpassen (Farben, Schriftgrößen, Abstände)

Alle Werte für das Aussehen stehen gesammelt und kommentiert in **`app/static/css/theme.css`**. Wert ändern, Datei speichern, im Browser `F5` drücken. Ein Neustart von hornet-ARC ist nicht nötig.

| Was soll sich ändern? | Wo in `theme.css` |
|---|---|
| Alle Schriften auf einmal größer oder kleiner | `--font-scale` (z. B. `1.1` = 10 % größer) |
| Eckenrundung von Karten, Buttons, Feldern | `--radius` |
| Schriftart | `--font-body`, `--font-display`, `--font-mono` |
| Größe einzelner Texte (Titel, Tabelle, Buttons, Formular …) | Abschnitt 3, `--text-…` |
| Innenabstände und Lücken (Padding) | Abschnitt 4, z. B. `--button-pad`, `--table-cell-pad`, `--detail-pad` |
| Breite des Formulars, Feldbreiten, Tabelle/Steckbrief-Verhältnis | Abschnitt 5, z. B. `--panel-width` (Standard `75vw` = 3/4) |
| Glas-Effekt, Schatten, Deckkraft der Blumenwiese | Abschnitt 6 |
| Farben im hellen Schema | Abschnitt 7 |
| Farben im dunklen Schema | Abschnitt 8 |

Die Anordnung der Elemente (Raster, Spalten, Umbrüche auf Handy und Tablet) steht in `app/static/css/app.css`. Dort werden nur die Variablen aus `theme.css` verwendet, für reine Designänderungen muss diese Datei nicht angefasst werden.

## Projektstruktur

```
run.py                      Start (Port, Browser öffnen)
Dockerfile, docker-compose.yml   Betrieb als Container
.env.example                Vorlage für Einstellungen (LLM, Port, Tracing)
tests/                      Tests (python -m unittest)
app/
  main.py                   Aufbau der App: Start, Endpunkte und Oberfläche einbinden
  middleware.py             Betrieb unter einem Unterpfad (/hornet), Cache-Regel
  routes/                   Endpunkte der REST-API
    referenzen.py           Referenzen lesen, anlegen, ändern, löschen
    steckbriefe.py          Word-Download
    pflege.py               Abteilungskürzel umbenennen
    austausch.py            Import, CSV- und JSON-Export
    assistenz.py            LLM-Status, Live-Korrektur, Dokument-Auslesen
  labels.py                 Auswahllisten (KRITIS-Sektoren, Themen, Klassifizierung) und Feldlängen
  models.py                 Prüfung der Eingaben
  schema.py                 SQLite: Tabellen anlegen, ältere Datenbanken migrieren
  db.py                     SQLite: Lesen und Schreiben
  seed.py, demo_data.py     fiktive Beispielreferenzen
  formatierung.py           Zeitraum, Volumen und Dateinamen als Text
  export.py                 Dateiantworten: CSV, JSON, Word
  steckbrief_docx.py        Word-Steckbrief
  llm.py, korrektur.py, dokument.py, tracing.py   lokales LLM (Live-Korrektur, Dokument-Auslesen, Langfuse)
  static/
    index.html              Seitengerüst (nur HTML)
    favicon.svg, .ico       Hornisse als Symbol im Browser-Tab
    css/theme.css           Design-Einstellungen (Farben, Schriften, Größen, Abstände)
    css/app.css             Anordnung der Elemente
    js/app.js               Einstieg: lädt die Daten und verbindet die Teile
    js/tabelle.js           Referenztabelle und Seitenwechsel
    js/filter.js            Suche, Filter, Sortierung
    js/steckbrief.js        Steckbrief rechts
    js/merkliste.js         Merkliste und Sammel-Download
    js/formular.js          Formular; pruefung.js prüft die Werte vor dem Speichern
    js/dokument.js          PDF/Word hochladen
    js/korrektur.js         Live-Korrektur im Formular
    js/datenpflege.js       Abteilungskürzel umbenennen
    js/release-notes.js     Fenster hinter dem (i)
    js/theme.js             Hell/Dunkel-Umschalter
    js/config.js            Auswahllisten und feste Werte der Oberfläche
    js/zustand.js, speicher.js, meldungen.js, dom.js, api.js, format.js   gemeinsame Bausteine
    release-notes.html      Inhalt des (i) neben der Versionsnummer
```

Neue KRITIS-Sektoren, Themen oder Klassifizierungen in `app/labels.py` **und** `app/static/js/config.js` eintragen. Der Test `tests/test_labels.py` schlägt an, wenn die Listen nicht übereinstimmen.

Tests ausführen: `python -m unittest`

## Felder

| Feld | Pflicht | Hinweis |
|---|---|---|
| name | ja | Projektname |
| kunde | ja | Auftraggeber |
| von | ja | Monat, `JJJJ-MM` |
| bis | ja, außer `laufend` | Monat, `JJJJ-MM` |
| laufend | – | `true`, wenn das Projekt noch läuft |
| volumenPT | mindestens eins von beiden | Personentage, Zahl ≥ 0 |
| volumenEUR | mindestens eins von beiden | Auftragswert in Euro, Zahl ≥ 0 |
| sharepoint | ja (im Formular) | Link zum SharePoint, `https://…`. Ältere Einträge ohne Link bleiben gültig, beim Bearbeiten wird der Link nachgefragt. |
| beschreibung | ja | kurze Projektbeschreibung (max. 1500 Zeichen) |
| situation | – | Ausgangssituation des Kunden |
| herausforderungen | – | Herausforderungen |
| loesung | – | Lösung |
| sonstiges | – | Sonstiges |

## REST-API

Interaktive Doku: `<Adresse aus der Konsole>/docs`, z.B. http://127.0.0.1:38471/docs

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/referenzen?q=…&einheit=PT` | Liste, optional Suche/Filter |
| GET | `/api/referenzen/{id}` | eine Referenz |
| POST | `/api/referenzen` | anlegen |
| PUT | `/api/referenzen/{id}` | ändern |
| DELETE | `/api/referenzen/{id}` | löschen |
| POST | `/api/import` | Liste im JSON-Exportformat importieren |
| GET | `/api/referenzen/{id}/steckbrief.docx` | eine Referenz als Word-Datei |
| POST | `/api/steckbriefe.docx` | mehrere Referenzen in einer Word-Datei |
| GET | `/api/pflege/abteilungen` | Abteilungskürzel mit Anzahl |
| POST | `/api/pflege/abteilung-umbenennen` | Kürzel in allen Referenzen ändern |
| GET | `/api/export.csv` | alle als CSV (Excel, Semikolon) |
| GET | `/api/export.json` | alle als JSON |
| GET | `/api/health` | Statusprüfung |
| GET | `/api/llm-status` | Erreichbarkeit des lokalen LLM |
| POST | `/api/dokument-auslesen` | Formularwerte aus PDF/Word vorschlagen |
| POST | `/api/korrektur` | Text durch das lokale LLM korrigieren |

## SBOM (Stückliste der Abhängigkeiten)

Die SBOM listet alle Pakete im Docker-Image mit Version und Lizenz: Python-Pakete samt indirekten Abhängigkeiten und die Debian-Pakete des Basis-Images. Die GitHub Action erzeugt sie bei jedem Merge auf `main` neu aus dem veröffentlichten Image, sie passt also immer zum ausgelieferten Stand.

- **CycloneDX-Datei:** auf GitHub unter Actions > Docker-Image > jeweiliger Lauf > Artifacts > `sbom`
- **Am Image selbst (SPDX):** `docker buildx imagetools inspect schiggyldk/hornet-arc:latest --format "{{ json .SBOM }}"`

Selbst erzeugen (PowerShell, Docker muss laufen):

```powershell
docker pull schiggyldk/hornet-arc:latest
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "${PWD}:/out" -e SYFT_FILE_METADATA_SELECTION=none anchore/syft:v1.58.0 docker:schiggyldk/hornet-arc:latest --source-name hornet-arc -o cyclonedx-json=/out/hornet-arc.cdx.json
```

## Lizenz

MIT, siehe [LICENSE](LICENSE).

## Kubernetes / Argo CD

Das Helm-Chart liegt unter `charts/hornet-arc` und nutzt das Image `schiggyldk/hornet-arc`
(Port 38471, SQLite unter `/data` auf einem PersistentVolumeClaim, Standard 1 Gi).

In Argo CD: Repository `https://github.com/LilianDK/hornet-ARC.git`, Revision `main`,
Pfad `charts/hornet-arc`. Fertige Application: `kubectl apply -n argocd -f argocd/hornet-arc.yaml`.

Einstellungen in Argo CD unter Helm: Values Files `values-prod.yaml`, dazu bei Bedarf diese Parameter:

| Parameter | Bedeutung |
|---|---|
| `llm.baseUrl` | Adresse des LLM-Servers |
| `llm.model` | Modellname |
| `llm.verifyTls` | `false` nur bei selbstsignierten Zertifikaten im eigenen Netz |
| `existingSecret` | Name eines Secrets mit z. B. `HORNET_LLM_API_KEY`. Fehlt es, startet die App ohne diese Werte. Nach dem Anlegen den Pod neu starten. |

Läuft die App unter einem Unterpfad (z. B. `https://host/hornet/`), `basePath: /hornet` setzen
(oder `HORNET_ROOT_PATH=/hornet`). Der Proxy darf den Präfix abschneiden oder weiterreichen.
