"""Datenpflege: Abteilungskürzel auflisten und umbenennen."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import db
from ..models import UmbenennenIn

router = APIRouter()


@router.get("/api/pflege/abteilungen")
def abteilungen():
    """Alle verwendeten Abteilungskürzel mit der Zahl der Referenzen."""
    with db.connect() as con:
        return db.count_abteilungen(con)


@router.post("/api/pflege/abteilung-umbenennen")
def abteilung_umbenennen(data: UmbenennenIn):
    """Ein Abteilungskürzel in allen Referenzen umbenennen (z. B. nach einer Umorganisation)."""
    neu = data.neu.strip()
    if not neu:
        raise HTTPException(422, "Das neue Kürzel darf nicht leer sein.")
    with db.connect() as con:
        return {"geaendert": db.rename_abteilung(con, data.alt, neu)}
