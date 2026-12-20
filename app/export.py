"""Exporte: CSV, JSON und Word-Steckbriefe (Formatierung von Zeitraum und Volumen)."""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime
from urllib.parse import quote

from fastapi import Response

WORD_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# (Feld, Spaltenüberschrift) im CSV-Export
EXPORT_COLS = [
    ("refnr", "ID"), ("name", "Projektname"), ("kunde", "Auftraggeber"), ("von", "Von"), ("bis", "Bis"),
    ("laufend", "Laufend"), ("volumenPT", "Volumen PT"), ("volumenEUR", "Volumen EUR"),
    ("klassifizierung", "Klassifizierung"), ("abteilung", "Informationsquelle"), ("sharepoint", "SharePoint"),
    ("kritis", "KRITIS-Sektor"), ("themen", "Themen"), ("beschreibung", "Projektbeschreibung"),
    ("situation", "Ausgangssituation"), ("herausforderungen", "Herausforderungen"), ("loesung", "Lösung"),
    ("sonstiges", "Sonstiges"),
]


# ---------- Formatierung ----------
def fmt_monat(m: str) -> str:
    """"2024-03" -> "03/2024", "2024" bleibt "2024"."""
    if not m:
        return ""
    return f"{m[5:7]}/{m[:4]}" if len(m) == 7 else m


def fmt_zeitraum(r: dict) -> str:
    return f"{fmt_monat(r['von'])} – {'heute' if r['laufend'] else fmt_monat(r['bis'])}"


def fmt_volumen(r: dict) -> str:
    """"420 PT · 95.000 €", oder nur der angegebene Teil."""
    teile = []
    if r.get("volumenPT") is not None:
        pt = f"{r['volumenPT']:,.1f}".rstrip("0").rstrip(".")
        teile.append(pt.replace(",", "X").replace(".", ",").replace("X", ".") + " PT")
    if r.get("volumenEUR") is not None:
        teile.append(f"{r['volumenEUR']:,.0f} €".replace(",", "."))
    return " · ".join(teile) or "–"


def zeitraum_volumen(r: dict) -> tuple[str, str]:
    return fmt_zeitraum(r), fmt_volumen(r)


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9ÄÖÜäöüß-]+", "-", text).strip("-")[:60]


# ---------- Dateiantworten ----------
def _attachment(name: str) -> dict:
    return {"Content-Disposition": f'attachment; filename="{name}"'}


def word_response(data: bytes, name: str) -> Response:
    ascii_name = name.encode("ascii", "replace").decode()
    return Response(data, media_type=WORD_MIME, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"})


def _csv_cell(r: dict, key: str):
    v = r[key]
    if key == "laufend":
        return "ja" if v else "nein"
    if key == "themen":
        return "; ".join(v)
    if key in ("volumenPT", "volumenEUR"):
        return "" if v is None else str(v).replace(".", ",")
    return v


def csv_response(refs: list[dict]) -> Response:
    """Excel-freundliches CSV: Semikolon, UTF-8 mit BOM."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([title for _, title in EXPORT_COLS])
    for r in refs:
        w.writerow([_csv_cell(r, key) for key, _ in EXPORT_COLS])
    name = f"projektreferenzen-{datetime.now():%Y-%m-%d}.csv"
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers=_attachment(name))


def json_response(refs: list[dict]) -> Response:
    data = [{k: v for k, v in r.items() if k != "id"} for r in refs]
    name = f"projektreferenzen-{datetime.now():%Y-%m-%d}.json"
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers=_attachment(name))
