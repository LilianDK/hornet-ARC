"""Read a PDF or Word document and let the local LLM pre-fill the reference form (see llm.py).

The values are only suggestions: the user checks them in the form and saves them.
"""
from __future__ import annotations

import io
import json
import zipfile
from xml.etree import ElementTree

from .labels import KRITIS, MAX_LAENGE, MONTH, THEMEN
from .llm import generate

MAX_CHARS = 24000  # text sent to the LLM
TEXT_KEYS = ("name", "kunde", "beschreibung", "situation", "herausforderungen", "loesung", "sonstiges", "abteilung")

PROMPT = """Lies das folgende Dokument über ein Projekt und fülle daraus einen Steckbrief für eine Projektreferenz.
Antworte ausschließlich mit einem JSON-Objekt mit genau diesen Schlüsseln:
  "name": Projektname (kurz),
  "kunde": Auftraggeber,
  "von": Projektbeginn als "JJJJ-MM" (oder nur "JJJJ", wenn der Monat unbekannt ist),
  "bis": Projektende als "JJJJ-MM" oder "JJJJ" (leer, wenn das Projekt noch läuft oder unbekannt),
  "laufend": true, wenn das Projekt noch läuft, sonst false,
  "volumenPT": Aufwand in Personentagen als Zahl, sonst null,
  "volumenEUR": Auftragswert in Euro als Zahl, sonst null (beide angeben, wenn beides genannt ist),
  "beschreibung": kurze Projektbeschreibung, höchstens 1500 Zeichen,
  "situation": Ausgangssituation des Kunden,
  "herausforderungen": Herausforderungen,
  "loesung": Lösung,
  "sonstiges": weitere relevante Angaben,
  "abteilung": Kürzel der verantwortlichen Abteilung bei uns, nur wenn im Dokument genannt (sonst ""),
  "kritis": KRITIS-Sektor des Auftraggebers, genau einer von: {kritis},
  "themen": Liste der zutreffenden Themen, nur aus: {themen}.
Übernimm nur, was im Dokument steht, und erfinde nichts. Unbekanntes bleibt "" bzw. null. {sprache}

Dokument:
{text}"""


IN_SPRACHE = {"de": "Schreibe auf Deutsch.", "en": "Schreibe auf Englisch. KRITIS-Sektor und Themen bleiben wie vorgegeben."}


class DokumentFehler(ValueError):
    """The document cannot be read."""


def text_aus_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError) as e:
        raise DokumentFehler("Die Word-Datei kann nicht gelesen werden (nur .docx wird unterstützt).") from e
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paras = []
    for p in ElementTree.fromstring(xml).iter(ns + "p"):
        paras.append("".join(t.text or "" for t in p.iter(ns + "t")))
    return "\n".join(p for p in paras if p.strip())


def text_aus_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise DokumentFehler("Zum Lesen von PDFs fehlt das Paket 'pypdf' (pip install -r requirements.txt).") from e
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:  # pypdf raises many different errors for broken files
        raise DokumentFehler("Die PDF-Datei kann nicht gelesen werden.") from e


def dokument_text(dateiname: str, data: bytes) -> str:
    name = dateiname.lower()
    if name.endswith(".pdf"):
        text = text_aus_pdf(data)
    elif name.endswith(".docx"):
        text = text_aus_docx(data)
    else:
        raise DokumentFehler("Bitte eine PDF- oder Word-Datei (.docx) hochladen.")
    if not text.strip():
        raise DokumentFehler("Im Dokument wurde kein Text gefunden (z. B. eingescanntes PDF ohne Texterkennung).")
    return text


def felder_aus_dokument(dateiname: str, data: bytes, lang: str = "de") -> dict | None:
    """Form values suggested by the LLM in the language of the form, or None if no LLM is reachable."""
    text = dokument_text(dateiname, data)[:MAX_CHARS]
    prompt = PROMPT.format(text=text, kritis=", ".join(KRITIS), themen=", ".join(THEMEN), sprache=IN_SPRACHE[lang])
    answer = generate(prompt, json_mode=True, name="dokument-auslesen")
    if answer is None:
        return None
    try:
        # tolerate code fences or a sentence around the JSON object
        raw = json.loads(answer[answer.find("{"): answer.rfind("}") + 1])
    except ValueError as e:
        raise DokumentFehler("Das LLM hat keine verwertbare Antwort geliefert. Bitte erneut versuchen.") from e
    return bereinige(raw if isinstance(raw, dict) else {})


def bereinige(raw: dict) -> dict:
    """Keep only known keys with values the form accepts."""
    out: dict = {}
    for k in TEXT_KEYS:
        v = raw.get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()[: MAX_LAENGE[k]]
    for k in ("von", "bis"):
        v = str(raw.get(k) or "").strip()
        if MONTH.match(v):
            out[k] = v
    out["laufend"] = bool(raw.get("laufend")) and "bis" not in out
    for k in ("volumenPT", "volumenEUR"):
        try:
            wert = float(raw.get(k))
            if wert >= 0:
                out[k] = wert
        except (TypeError, ValueError):
            pass
    if raw.get("kritis") in KRITIS:
        out["kritis"] = raw["kritis"]
    themen = raw.get("themen")
    if isinstance(themen, list):
        out["themen"] = [t for t in THEMEN if t in themen]
    return out
