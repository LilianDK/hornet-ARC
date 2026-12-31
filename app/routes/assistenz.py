"""Lokales LLM: Status, Live-Korrektur und Dokument-Auslesen."""
from __future__ import annotations

import base64
import binascii

from fastapi import APIRouter, Depends, HTTPException

from .. import llm
from ..dokument import DokumentFehler, felder_aus_dokument
from ..korrektur import korrigiere
from ..models import DokumentIn, KorrekturIn
from .referenzen import sprache

router = APIRouter()


@router.get("/api/llm-status")
def llm_status():
    """Ob der lokale LLM-Server erreichbar ist und das eingestellte Modell anbietet."""
    return llm.status()


@router.post("/api/korrektur")
def korrektur(data: KorrekturIn):
    """Tipp- und Rechtschreibkorrektur durch das lokale LLM. `korrigiert` ist null, wenn kein LLM erreichbar ist."""
    fixed, ok = korrigiere(data.text)
    return {"korrigiert": fixed if fixed != data.text else None, "verfuegbar": ok}


@router.post("/api/dokument-auslesen")
def dokument_auslesen(data: DokumentIn, lang: str = Depends(sprache)):
    """PDF/Word lesen und das lokale LLM Formularwerte vorschlagen lassen (es wird nichts gespeichert)."""
    try:
        raw = base64.b64decode(data.inhalt_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(400, "Datei konnte nicht übertragen werden.")
    try:
        felder = felder_aus_dokument(data.dateiname, raw, lang)
    except DokumentFehler as e:
        raise HTTPException(422, str(e))
    if felder is None:
        raise HTTPException(503, "Das lokale LLM ist abgeschaltet, nicht erreichbar oder das Modell fehlt. Die Felder lassen sich von Hand ausfüllen.")
    return {"felder": felder}
