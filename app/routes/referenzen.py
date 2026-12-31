"""Referenzen lesen, anlegen, ändern und löschen."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response

from .. import bilingual, db, uebersetzung
from ..models import Referenz, ReferenzIn

router = APIRouter()


def sprache(x_language: Optional[str] = Header(None, description="Sprache der Texte: de oder en")) -> str:
    return bilingual.language(x_language)


def gezeigt(con, ref: dict, lang: str) -> dict:
    return uebersetzung.in_sprache([ref], uebersetzung.eintraege(con, ref["id"]), lang)[0]


def nicht_gefunden() -> HTTPException:
    return HTTPException(404, "Referenz nicht gefunden")


def gefunden(r: Optional[dict]) -> dict:
    """Die Referenz selbst, oder Antwort 404, wenn es sie nicht gibt."""
    if not r:
        raise nicht_gefunden()
    return r


@router.get("/api/referenzen", response_model=list[Referenz])
def list_referenzen(q: Optional[str] = Query(None, description="Volltextsuche"),
                    einheit: Optional[Literal["PT", "EUR"]] = None, lang: str = Depends(sprache)):
    with db.connect() as con:
        return uebersetzung.in_sprache(db.fetch_all(con, q, einheit), uebersetzung.eintraege(con), lang)


@router.get("/api/referenzen/{ref_id}", response_model=Referenz)
def get_referenz(ref_id: str, lang: str = Depends(sprache)):
    with db.connect() as con:
        return gezeigt(con, gefunden(db.fetch_one(con, ref_id)), lang)


@router.get("/api/referenzen/{ref_id}/uebersetzungen")
def list_uebersetzungen(ref_id: str):
    """Herkunft der Übersetzungen: Quelle, Übersetzung, Richtung, Zeit, Modell, Version der Anweisung und Person."""
    with db.connect() as con:
        gefunden(db.fetch_one(con, ref_id))
        return uebersetzung.protokoll(con, ref_id)


@router.post("/api/referenzen", response_model=Referenz, status_code=201)
def create_referenz(data: ReferenzIn, lang: str = Depends(sprache)):
    with db.connect() as con:
        r = db.insert(con, data.model_dump(), lang=lang)
        r = gezeigt(con, r, lang)
    uebersetzung.arbeiter.wake()
    return r


@router.put("/api/referenzen/{ref_id}", response_model=Referenz)
def update_referenz(ref_id: str, data: ReferenzIn, lang: str = Depends(sprache)):
    with db.connect() as con:
        r = gezeigt(con, gefunden(db.update(con, ref_id, data.model_dump(), lang, data.geaendert)), lang)
    uebersetzung.arbeiter.wake()
    return r


@router.delete("/api/referenzen/{ref_id}", status_code=204)
def delete_referenz(ref_id: str):
    with db.connect() as con:
        geloescht = db.delete(con, ref_id)
    if not geloescht:
        raise nicht_gefunden()
    return Response(status_code=204)
