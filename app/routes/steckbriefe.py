"""Word-Steckbriefe herunterladen."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException

from .. import db
from ..export import word_response
from ..formatierung import slug
from ..models import AuswahlIn
from ..steckbrief_docx import steckbriefe_docx
from .referenzen import gefunden

router = APIRouter()


@router.get("/api/referenzen/{ref_id}/steckbrief.docx")
def steckbrief_word(ref_id: str):
    """Eine Referenz als Word-Datei (Steckbrief)."""
    with db.connect() as con:
        r = gefunden(db.fetch_one(con, ref_id))
    return word_response(steckbriefe_docx([r]), f"{r.get('refnr') or 'Referenz'}-{slug(r['name'])}.docx")


@router.post("/api/steckbriefe.docx")
def steckbriefe_word(data: AuswahlIn):
    """Mehrere Referenzen (z. B. die gemerkten) in einer Word-Datei, ein Steckbrief je Seite."""
    with db.connect() as con:
        refs = [r for rid in dict.fromkeys(data.ids) if (r := db.fetch_one(con, rid))]
    if not refs:
        raise HTTPException(404, "Keine der gemerkten Referenzen gefunden")
    refs.sort(key=lambda r: r.get("refnr") or "")
    return word_response(steckbriefe_docx(refs), f"hornet-arc-steckbriefe-{datetime.now():%Y-%m-%d}.docx")
