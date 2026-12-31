# hornet-ARC – project references

Small Python microservice (FastAPI + SQLite) for recording, searching, editing and exporting project references, with a web interface.

## About hornet-ARC

- **Purpose:** maintain and curate project references in one central place, which means recording, editing and finding them again.
- **Search:** simple keyword search. Only references that contain all the terms entered are shown. There is no semantic or AI-based search.
- **Status:** prototype. Features and stored data may still change, and permanently stable operation is not guaranteed.
- **Operation and information security:** runs on internal infrastructure and is covered by the same information security approvals as the other internal applications. There is no connection to public cloud services such as Copilot.

## Getting started (Windows, PowerShell)

```powershell
cd "D:\Programming Projects\hornet-ARC"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

The browser opens automatically. The address is also shown in the console, e.g. `http://127.0.0.1:38471`.

If port 38471 is taken, the service looks for the next free port itself. To choose a different start port: `python run.py --port 9000`. To keep the browser closed: `--no-browser`.

## Languages

The interface is available in German and English. The button in the header shows the language you can switch to (“EN” or “DE”). The browser remembers the choice; without one, the app starts in German. Switching keeps everything that has been typed into a form.

- The switch covers the interface, the selection lists, the messages of the server and the release notes. Numbers and dates follow the language.
- What people entered is translated in both directions, see below. Names, clients, department codes and links stay as they are. The Word fact sheet and the CSV and JSON exports stay in German.
- Selection values such as `Energie` or `Vertraulich` are stored in German and only displayed in English.

German is the language in the code. The English texts are in `app/static/js/lang-en.js` (German text → English text), and `app/static/js/lang.js` applies them to the page. Elements with `translate="no"` are never translated. `tests/test_lang.py` fails if a text of the page or a message of the server has no English version.

### Translation of the entries

German and English have equal rank. Whoever changes a text in one language makes it the source, and the connected local LLM overwrites the other version in the background. A translation never starts another one.

- **Fields:** project description, initial situation, challenges, solution and other information. Entries of fewer than three words are the same in both languages.
- **Without a model:** the text is saved, the other version stays as it was and is marked “Übersetzung ausstehend” (translation pending). hornet-ARC tries again after every save and every 5 minutes. Texts from before this function count as German and are translated the same way. `HORNET_LLM=0` switches this off as well.
- **Check:** an answer that is empty, far too long or short, or that has lost a number is rejected, and the translation stays pending until the next restart or change.
- **Lineage:** every translation is recorded with source, translation, direction, time, model, prompt version and person (empty, because hornet-ARC has no sign-in). The fact sheet shows it under “Übersetzungen” (translations), the API under `GET /api/referenzen/{id}/uebersetzungen`. The server log contains the same without the texts, e.g. `translation referenzen/3f2a…/situation de->en model=gemma4 prompt=1 source=9c1e…`. If a reference is deleted, its translations are deleted as well.
- **API:** the header `X-Language: de` or `en` sets the language of the texts in requests and answers, without it German applies. On `PUT`, the list `geaendert` names the fields that were really changed. Values read from a document come in the language of the form.

The rules and the prompt are in `app/bilingual.py`, the storage is in `app/uebersetzung.py` (tables `uebersetzungen` and `uebersetzungsprotokoll`).

## Data

The references are in `data\referenzen.db` (SQLite, created at the first start). For a backup, copy this file or export the references as JSON through `/api/export.json`. Different location: environment variable `HORNET_DB`.

## Getting started with Docker

Requires Docker Desktop and a free Docker account: the base images are [Docker Hardened Images](https://docs.docker.com/dhi/) from `dhi.io` and need a sign-in.

```powershell
docker login dhi.io              # once, with your Docker ID
docker compose up -d --build
```

hornet-ARC then runs at `http://localhost:38471`. The references are in the Docker volume `hornet-arc-data` and are kept when the image is rebuilt. `docker compose down` stops the service, `docker compose down -v` **also deletes the data**.

- hornet-ARC has no sign-in. The port is therefore only reachable on your own computer. For access from the network, set `HORNET_BIND=0.0.0.0`.
- Different port on the computer: `HORNET_PORT=9000`
- Start without sample data: `HORNET_DEMO=0`

The image contains no shell and no package manager and runs as user 10001 without root rights. `docker exec ... sh` therefore does not work, `docker exec ... python` does. If you use your own folder instead of the volume, it must be writable for user 10001 under `/data`.

The GitHub Action `Docker-Image` builds and checks the image for every pull request and only publishes it after the merge to `main`. The secret `DOCKERHUB_TOKEN` also serves as the sign-in for `dhi.io`. Pull requests from forks have no access to it and are skipped.

The container uses its own database, not `data\referenzen.db`. Export existing references as JSON and import them through `/api/import`.

## Connecting a local LLM

Two features use a locally operated LLM:

- **Read a document:** upload a PDF or Word file (`.docx`) in the form “New reference”. The LLM prefills the fields, and nothing is saved until you have checked them.
- **Live correction:** while you write, typing and spelling mistakes are checked after a short pause. `Enter` accepts the suggestion, `Esc` discards it.

Any server with an OpenAI-compatible API (`/v1/chat/completions`) can be connected. The default is Ollama on your own computer; no public cloud service is configured. The document contents go to the address you set, so only enter an approved internal server there.

| Variable | Meaning | Default |
|---|---|---|
| `HORNET_LLM_URL` | address of the LLM server, with or without `/v1` | `http://localhost:11434`, in Docker Compose `http://host.docker.internal:11434` |
| `HORNET_LLM_MODEL` | model name as the server lists it under `/v1/models` | `gemma4` |
| `HORNET_LLM_API_KEY` | only if the server requires a key | empty |
| `HORNET_LLM_TIMEOUT` | waiting time per request in seconds | `120` |
| `HORNET_LLM_VERIFY_TLS` | `0` does not check the certificate, only for self-signed certificates in your own network | `1` |
| `HORNET_LLM` | `0` switches off all LLM features | `1` |

The easiest way is to copy `.env.example` to `.env` and adjust it there. The file applies to `python run.py` and to Docker Compose. Restart hornet-ARC afterwards.

Usual addresses when the LLM server runs on the same computer:

| Server | `python run.py` | Docker Compose |
|---|---|---|
| Ollama | `http://localhost:11434` | `http://host.docker.internal:11434` |
| LM Studio | `http://localhost:1234` | `http://host.docker.internal:1234` |
| vLLM | `http://localhost:8000` | `http://host.docker.internal:8000` |

In the container, `localhost` points to the container itself, hence `host.docker.internal` there. On Linux, the LLM server must also listen on the Docker interface for this (Ollama: `OLLAMA_HOST=0.0.0.0`).

Example with Ollama:

```
ollama pull gemma4
ollama serve        # if Ollama is not already running as a service
```

The context window of the model should hold at least 16,000 tokens, otherwise long documents are cut off (Ollama: `OLLAMA_CONTEXT_LENGTH=16384`). With `OLLAMA_KEEP_ALIVE=30m` the model stays loaded longer, and corrections arrive quickly even after a break.

If no LLM is reachable, everything else keeps working normally. The form shows a notice with the cause at the top, and you can also check it at `/api/llm-status`.

## Tracing with Langfuse (optional)

The LLM calls (live correction, reading documents, preloading) can be reported to a **self-hosted** Langfuse instance: prompt, answer, model, duration, number of tokens and errors. Tracing is off as long as not all of the first three variables are set:

- `LANGFUSE_HOST`: address of the internal Langfuse instance, e.g. `http://langfuse.intern:3000`
- `LANGFUSE_PUBLIC_KEY`: public key of the Langfuse project (`pk-lf-…`)
- `LANGFUSE_SECRET_KEY`: secret key of the Langfuse project (`sk-lf-…`)
- `LANGFUSE_RELEASE` (optional): version identifier attached to every trace

Langfuse Cloud (`*.langfuse.com`) is deliberately not contacted because hornet-ARC has no connection to the public cloud. If `LANGFUSE_HOST` points there, tracing stays off. The traces contain the texts entered and document contents. The Langfuse instance therefore needs the same information security approval as hornet-ARC. If Langfuse fails, hornet-ARC keeps running normally.

## Adjusting the design (colours, font sizes, spacing)

All values for the look are collected, with comments, in **`app/static/css/theme.css`**. Change the value, save the file and press `F5` in the browser. hornet-ARC does not have to be restarted.

| What should change? | Where in `theme.css` |
|---|---|
| All fonts larger or smaller at once | `--font-scale` (e.g. `1.1` = 10 % larger) |
| Rounded corners of cards, buttons, fields | `--radius` |
| Typeface | `--font-body`, `--font-display`, `--font-mono` |
| Size of individual texts (title, table, buttons, form …) | section 3, `--text-…` |
| Padding and gaps | section 4, e.g. `--button-pad`, `--table-cell-pad`, `--detail-pad` |
| Width of the form, field widths, ratio of table to fact sheet | section 5, e.g. `--panel-width` (default `75vw` = 3/4) |
| Glass effect, shadows, opacity of the flower meadow | section 6 |
| Colours in the light scheme | section 7 |
| Colours in the dark scheme | section 8 |

The arrangement of the elements (grid, columns, breakpoints on phones and tablets) is in `app/static/css/app.css`. It only uses the variables from `theme.css`, so this file does not have to be touched for pure design changes.

## Project structure

```
run.py                      start (port, open browser)
Dockerfile, docker-compose.yml   operation as a container
.env.example                template for settings (LLM, port, tracing)
tests/                      tests (python -m unittest)
app/
  main.py                   structure of the app: startup, includes endpoints and interface
  middleware.py             operation under a subpath (/hornet), cache rule
  routes/                   endpoints of the REST API
    referenzen.py           read, create, change, delete references
    steckbriefe.py          Word download
    pflege.py               rename department codes
    austausch.py            import, CSV and JSON export
    assistenz.py            LLM status, live correction, reading documents
  labels.py                 selection lists (critical infrastructure sectors, topics, classification) and field lengths
  models.py                 validation of the input
  schema.py                 SQLite: create tables, migrate older databases
  db.py                     SQLite: reading and writing
  seed.py, demo_data.py     fictitious sample references
  formatierung.py           period, volume and file names as text
  export.py                 file responses: CSV, JSON, Word
  steckbrief_docx.py        Word fact sheet
  llm.py, korrektur.py, dokument.py, tracing.py   local LLM (live correction, reading documents, Langfuse)
  static/
    index.html              page skeleton (HTML only)
    favicon.svg, .ico       hornet as the icon in the browser tab
    css/theme.css           design settings (colours, fonts, sizes, spacing)
    css/app.css             arrangement of the elements
    js/app.js               entry point: loads the data and connects the parts
    js/lang.js, lang-en.js  language button and English texts
    js/tabelle.js           table of references and paging
    js/filter.js            search, filters, sorting
    js/steckbrief.js        fact sheet on the right
    js/merkliste.js         bookmarks and combined download
    js/formular.js          form; pruefung.js checks the values before saving
    js/dokument.js          upload PDF/Word
    js/korrektur.js         live correction in the form
    js/datenpflege.js       rename department codes
    js/release-notes.js     window behind the (i)
    js/theme.js             light/dark switch
    js/config.js            selection lists and fixed values of the interface
    js/zustand.js, speicher.js, meldungen.js, dom.js, api.js, format.js   shared building blocks
    release-notes.html      content of the (i) next to the version number, release-notes.en.html in English
```

Enter new critical infrastructure sectors, topics or classifications in `app/labels.py` **and** `app/static/js/config.js`, plus their English version in `lang-en.js`. The test `tests/test_labels.py` fails if the lists do not match.

Run the tests: `python -m unittest`

## Fields

| Field | Mandatory | Note |
|---|---|---|
| name | yes | project name |
| kunde | yes | client |
| von | yes | start month, `YYYY-MM` |
| bis | yes, except with `laufend` | end month, `YYYY-MM` |
| laufend | – | `true` if the project is still running |
| volumenPT | at least one of the two | person-days, number ≥ 0 |
| volumenEUR | at least one of the two | contract value in euros, number ≥ 0 |
| sharepoint | yes (in the form) | link to SharePoint, `https://…`. Older entries without a link stay valid; the link is requested when editing. |
| beschreibung | yes | short project description (max. 1500 characters) |
| situation | – | initial situation of the client |
| herausforderungen | – | challenges |
| loesung | – | solution |
| sonstiges | – | other information |

## REST API

Interactive documentation: `<address from the console>/docs`, e.g. http://127.0.0.1:38471/docs

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/referenzen?q=…&einheit=PT` | list, optional search/filter |
| GET | `/api/referenzen/{id}` | one reference |
| POST | `/api/referenzen` | create |
| PUT | `/api/referenzen/{id}` | change |
| DELETE | `/api/referenzen/{id}` | delete |
| POST | `/api/import` | import a list in the JSON export format |
| GET | `/api/referenzen/{id}/steckbrief.docx` | one reference as a Word file |
| POST | `/api/steckbriefe.docx` | several references in one Word file |
| GET | `/api/pflege/abteilungen` | department codes with their number |
| POST | `/api/pflege/abteilung-umbenennen` | change a code in all references |
| GET | `/api/export.csv` | all as CSV (Excel, semicolon) |
| GET | `/api/export.json` | all as JSON |
| GET | `/api/health` | status check |
| GET | `/api/llm-status` | reachability of the local LLM |
| POST | `/api/dokument-auslesen` | suggest form values from PDF/Word |
| POST | `/api/korrektur` | correct a text with the local LLM |

## SBOM (bill of materials)

The SBOM lists all packages in the Docker image with version and licence: Python packages including indirect dependencies, and the Debian packages of the base image. The GitHub Action creates it anew from the published image on every merge to `main`, so it always matches the delivered state.

- **CycloneDX file:** on GitHub under Actions > Docker-Image > the respective run > Artifacts > `sbom`
- **On the image itself (SPDX):** `docker buildx imagetools inspect schiggyldk/hornet-arc:latest --format "{{ json .SBOM }}"`

Create it yourself (PowerShell, Docker must be running):

```powershell
docker pull schiggyldk/hornet-arc:latest
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "${PWD}:/out" -e SYFT_FILE_METADATA_SELECTION=none anchore/syft:v1.58.0 docker:schiggyldk/hornet-arc:latest --source-name hornet-arc -o cyclonedx-json=/out/hornet-arc.cdx.json
```

## Licence

MIT, see [LICENSE](LICENSE).

## Kubernetes / Argo CD

The Helm chart is in `charts/hornet-arc` and uses the image `schiggyldk/hornet-arc`
(port 38471, SQLite under `/data` on a PersistentVolumeClaim, default 1 Gi).

In Argo CD: repository `https://github.com/LilianDK/hornet-ARC.git`, revision `main`,
path `charts/hornet-arc`. Ready-made application: `kubectl apply -n argocd -f argocd/hornet-arc.yaml`.

Settings in Argo CD under Helm: values files `values-prod.yaml`, plus these parameters if needed:

| Parameter | Meaning |
|---|---|
| `llm.baseUrl` | address of the LLM server |
| `llm.model` | model name |
| `llm.verifyTls` | `false` only for self-signed certificates in your own network |
| `existingSecret` | name of a secret with, for example, `HORNET_LLM_API_KEY`. If it is missing, the app starts without these values. Restart the pod after creating it. |

If the app runs under a subpath (e.g. `https://host/hornet/`), set `basePath: /hornet`
(or `HORNET_ROOT_PATH=/hornet`). The proxy may cut off the prefix or pass it on.
