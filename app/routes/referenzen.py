"""Referenzen lesen, anlegen, ändern und löschen."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Response

from .. import db
from ..models import Referenz, ReferenzIn

router = APIRouter()


def nicht_gefunden() -> HTTPException:
    return HTTPException(404, "Referenz nicht gefunden")


def gefunden(r: Optional[dict]) -> dict:
    """Die Referenz selbst, oder Antwort 404, wenn es sie nicht gibt."""
    if not r:
        raise nicht_gefunden()
    return r


@router.get("/api/referenzen", response_model=list[Referenz])
def list_referenzen(q: Optional[str] = Query(None, description="Volltextsuche"),
                    einheit: Optional[Literal["PT", "EUR"]] = None):
    with db.connect() as con:
        return db.fetch_all(con, q, einheit)


@router.get("/api/referenzen/{ref_id}", response_model=Referenz)
def get_referenz(ref_id: str):
    with db.connect() as con:
        return gefunden(db.fetch_one(con, ref_id))


@router.post("/api/referenzen", response_model=Referenz, status_code=201)
def create_referenz(data: ReferenzIn):
    with db.connect() as con:
        return db.insert(con, data.model_dump())


@router.put("/api/referenzen/{ref_id}", response_model=Referenz)
def update_referenz(ref_id: str, data: ReferenzIn):
    with db.connect() as con:
        return gefunden(db.update(con, ref_id, data.model_dump()))


@router.delete("/api/referenzen/{ref_id}", status_code=204)
def delete_referenz(ref_id: str):
    with db.connect() as con:
        geloescht = db.delete(con, ref_id)
    if not geloescht:
        raise nicht_gefunden()
    return Response(status_code=204)
