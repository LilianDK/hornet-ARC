"""hornet-ARC: Microservice für Projektreferenzen (FastAPI + SQLite).

Aufbau:
    routes/             Endpunkte der REST-API, je Thema eine Datei
    middleware.py       Unterpfad (z. B. /hornet) und Cache-Regel der Oberfläche
    labels.py           Auswahllisten (KRITIS, Themen, Klassifizierung) und Feldlängen
    models.py           Eingabeprüfung der API
    schema.py, db.py    SQLite: Anlegen und Migration, Lesen und Schreiben
    seed.py             Beispieldaten aus demo_data.py
    formatierung.py     Zeitraum, Volumen und Dateinamen als Text
    bilingual.py, uebersetzung.py   Texte auf Deutsch und Englisch, Übersetzung im Hintergrund
    export.py           CSV-, JSON- und Word-Download
    steckbrief_docx.py  Word-Steckbrief
    llm.py, korrektur.py, dokument.py, tracing.py   lokales LLM
    static/             Weboberfläche (HTML, CSS, JS)
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import llm, uebersetzung
from .middleware import RootPathMiddleware, no_stale_static, normalize_prefix
from .routes import assistenz, austausch, pflege, referenzen, steckbriefe
from .schema import init_db
from .seed import seed_demo

__version__ = "1.2.0"
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Unterpfad, unter dem hornet-ARC hinter einem Reverse-Proxy/Ingress läuft (z. B. "/hornet").
ROOT_PATH = normalize_prefix(os.environ.get("HORNET_ROOT_PATH", ""))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.environ.get("HORNET_DEMO", "1") != "0":
        seed_demo()
    llm.warmup()
    if llm.ENABLED:
        uebersetzung.arbeiter.start()
    yield
    uebersetzung.arbeiter.stop()


app = FastAPI(title="hornet-ARC Projektreferenzen", version=__version__, lifespan=lifespan)
app.middleware("http")(no_stale_static)
# Zuletzt hinzugefügt = läuft zuerst, also vor no_stale_static und dem Routing.
app.add_middleware(RootPathMiddleware, prefix=ROOT_PATH)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


for bereich in (assistenz, referenzen, steckbriefe, pflege, austausch):
    app.include_router(bereich.router)

# ---------- Oberfläche ----------
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
