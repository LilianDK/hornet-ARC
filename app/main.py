"""hornet-ARC: Microservice für Projektreferenzen (FastAPI + SQLite).

Aufbau:
    labels.py           Auswahllisten (KRITIS, Themen, Klassifizierung)
    models.py           Eingabeprüfung der API
    db.py               SQLite: Schema, Lesen, Schreiben
    seed.py             Beispieldaten aus demo_data.py
    export.py           CSV, JSON, Word-Download
    steckbrief_docx.py  Word-Steckbrief
    llm.py, korrektur.py, dokument.py, tracing.py   lokales LLM
    static/             Weboberfläche (HTML, CSS, JS)
"""
from __future__ import annotations

import base64
import binascii
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .export import csv_response, json_response, slug, word_response, zeitraum_volumen
from .models import AuswahlIn, DokumentIn, KorrekturIn, Referenz, ReferenzIn, UmbenennenIn

__version__ = "1.0.0"
STATIC_DIR = db.BASE_DIR / "static"
NOT_FOUND = "Referenz nicht gefunden"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    if os.environ.get("HORNET_DEMO", "1") != "0":
        from .seed import seed_demo

        seed_demo()
    from .llm import warmup

    warmup()
    yield


app = FastAPI(title="hornet-ARC Projektreferenzen", version=__version__, lifespan=lifespan)

# Unterpfad, unter dem hornet-ARC hinter einem Reverse-Proxy/Ingress läuft (z. B. "/hornet").
# Anfragen mit diesem Präfix werden auf "/" abgebildet; ohne Präfix funktioniert alles wie bisher.
ROOT_PATH = "/" + os.environ.get("HORNET_ROOT_PATH", "").strip("/")
ROOT_PATH = "" if ROOT_PATH == "/" else ROOT_PATH


@app.middleware("http")
async def no_stale_static(request: Request, call_next):
    """Oberfläche (HTML/CSS/JS) immer neu prüfen lassen, damit Änderungen nach einem Neuladen sofort sichtbar sind."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class RootPathMiddleware:
    """Entfernt ROOT_PATH vom Anfangspfad, damit der Dienst unter /hornet/... wie unter /... antwortet."""

    def __init__(self, app, prefix: str):
        self.app, self.prefix = app, prefix

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and self.prefix:
            path = scope["path"]
            if path == self.prefix:  # /hornet -> /hornet/, sonst stimmen die relativen Links nicht
                query = scope.get("query_string", b"").decode()
                target = self.prefix + "/" + ("?" + query if query else "")
                await send({"type": "http.response.start", "status": 307,
                            "headers": [(b"location", target.encode()), (b"content-length", b"0")]})
                await send({"type": "http.response.body", "body": b""})
                return
            if path.startswith(self.prefix + "/"):
                scope = dict(scope, path=path[len(self.prefix):])
                if scope.get("raw_path"):
                    scope["raw_path"] = scope["raw_path"][len(self.prefix):]
        await self.app(scope, receive, send)


# Zuletzt hinzugefügt = läuft zuerst, also vor no_stale_static und dem Routing.
app.add_middleware(RootPathMiddleware, prefix=ROOT_PATH)


# ---------- Status ----------
@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


# ---------- Lokales LLM ----------
@app.get("/api/llm-status")
def llm_status():
    """Ob der lokale LLM-Server erreichbar ist und das eingestellte Modell anbietet."""
    from .llm import status

    return status()


@app.post("/api/korrektur")
def korrektur(data: KorrekturIn):
    """Tipp- und Rechtschreibkorrektur durch das lokale LLM. `korrigiert` ist null, wenn kein LLM erreichbar ist."""
    from .korrektur import korrigiere_mit_status

    fixed, ok = korrigiere_mit_status(data.text)
    return {"korrigiert": fixed if fixed is not None and fixed != data.text else None, "verfuegbar": ok}


@app.post("/api/dokument-auslesen")
def dokument_auslesen(data: DokumentIn):
    """PDF/Word lesen und das lokale LLM Formularwerte vorschlagen lassen (es wird nichts gespeichert)."""
    from .dokument import DokumentFehler, felder_aus_dokument

    try:
        raw = base64.b64decode(data.inhalt_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, "Datei konnte nicht übertragen werden.")
    try:
        felder = felder_aus_dokument(data.dateiname, raw)
    except DokumentFehler as e:
        raise HTTPException(422, str(e))
    if felder is None:
        raise HTTPException(503, "Das lokale LLM ist abgeschaltet, nicht erreichbar oder das Modell fehlt. Die Felder lassen sich von Hand ausfüllen.")
    return {"felder": felder}


# ---------- Referenzen ----------
@app.get("/api/referenzen", response_model=list[Referenz])
def list_referenzen(q: Optional[str] = Query(None, description="Volltextsuche"),
                    einheit: Optional[Literal["PT", "EUR"]] = None):
    with db.connect() as con:
        return db.fetch_all(con, q, einheit)


@app.get("/api/referenzen/{ref_id}", response_model=Referenz)
def get_referenz(ref_id: str):
    with db.connect() as con:
        r = db.fetch_one(con, ref_id)
    if not r:
        raise HTTPException(404, NOT_FOUND)
    return r


@app.post("/api/referenzen", response_model=Referenz, status_code=201)
def create_referenz(data: ReferenzIn):
    with db.connect() as con:
        return db.insert(con, data.model_dump())


@app.put("/api/referenzen/{ref_id}", response_model=Referenz)
def update_referenz(ref_id: str, data: ReferenzIn):
    with db.connect() as con:
        r = db.update(con, ref_id, data.model_dump())
    if not r:
        raise HTTPException(404, NOT_FOUND)
    return r


@app.delete("/api/referenzen/{ref_id}", status_code=204)
def delete_referenz(ref_id: str):
    with db.connect() as con:
        cur = con.execute("DELETE FROM referenzen WHERE id = ?", (ref_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, NOT_FOUND)
    return Response(status_code=204)


# ---------- Word-Steckbriefe ----------
@app.get("/api/referenzen/{ref_id}/steckbrief.docx")
def steckbrief_word(ref_id: str):
    """Eine Referenz als Word-Datei (Steckbrief)."""
    from .steckbrief_docx import steckbrief_docx

    r = get_referenz(ref_id)
    return word_response(steckbrief_docx(r, *zeitraum_volumen(r)), f"{r.get('refnr') or 'Referenz'}-{slug(r['name'])}.docx")


@app.post("/api/steckbriefe.docx")
def steckbriefe_word(data: AuswahlIn):
    """Mehrere Referenzen (z. B. die gemerkten) in einer Word-Datei, ein Steckbrief je Seite."""
    from .steckbrief_docx import steckbriefe_docx

    with db.connect() as con:
        refs = [r for rid in dict.fromkeys(data.ids) if (r := db.fetch_one(con, rid))]
    if not refs:
        raise HTTPException(404, "Keine der gemerkten Referenzen gefunden")
    refs.sort(key=lambda r: r.get("refnr") or "")
    return word_response(steckbriefe_docx([(r, *zeitraum_volumen(r)) for r in refs]),
                         f"hornet-arc-steckbriefe-{datetime.now():%Y-%m-%d}.docx")


# ---------- Datenpflege ----------
@app.get("/api/pflege/abteilungen")
def abteilungen():
    """Alle verwendeten Abteilungskürzel mit der Zahl der Referenzen."""
    with db.connect() as con:
        rows = con.execute("SELECT abteilung, COUNT(*) FROM referenzen GROUP BY abteilung ORDER BY abteilung").fetchall()
    return [{"kuerzel": a, "anzahl": n} for a, n in rows]


@app.post("/api/pflege/abteilung-umbenennen")
def abteilung_umbenennen(data: UmbenennenIn):
    """Ein Abteilungskürzel in allen Referenzen umbenennen (z. B. nach einer Umorganisation)."""
    neu = data.neu.strip()
    if not neu:
        raise HTTPException(422, "Das neue Kürzel darf nicht leer sein.")
    with db.connect() as con:
        n = con.execute("UPDATE referenzen SET abteilung = ?, updatedAt = ? WHERE abteilung = ?",
                        (neu, db.now(), data.alt)).rowcount
    return {"geaendert": n}


# ---------- Import und Export ----------
@app.post("/api/import")
def import_referenzen(items: list[dict]):
    """Importiert eine Liste von Referenzen (Format wie der JSON-Export)."""
    ok, fehler = 0, []
    with db.connect() as con:
        for i, raw in enumerate(items):
            try:
                data = ReferenzIn(**{k: raw.get(k) for k in ReferenzIn.model_fields if k in raw})
                db.insert(con, data.model_dump(), raw.get("createdAt"))
                ok += 1
            except Exception as e:  # noqa: BLE001
                fehler.append({"index": i, "fehler": str(e)})
    return {"importiert": ok, "fehler": fehler}


@app.get("/api/export.csv")
def export_csv():
    with db.connect() as con:
        return csv_response(db.fetch_all(con))


@app.get("/api/export.json")
def export_json():
    with db.connect() as con:
        return json_response(db.fetch_all(con))


# ---------- Oberfläche ----------
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
