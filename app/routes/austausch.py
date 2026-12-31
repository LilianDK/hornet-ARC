"""Import und Export aller Referenzen."""
from __future__ import annotations

from fastapi import APIRouter

from .. import db, uebersetzung
from ..export import csv_response, json_response
from ..models import ReferenzIn

router = APIRouter()


@router.post("/api/import")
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
    uebersetzung.arbeiter.wake()
    return {"importiert": ok, "fehler": fehler}


@router.get("/api/export.csv")
def export_csv():
    with db.connect() as con:
        return csv_response(db.fetch_all(con))


@router.get("/api/export.json")
def export_json():
    with db.connect() as con:
        return json_response(db.fetch_all(con))
