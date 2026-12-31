"""SQLite-Speicher für die Projektreferenzen: Verbindung, Lesen und Schreiben (Schema: schema.py)."""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import uebersetzung

DB_PATH = Path(os.environ.get("HORNET_DB", Path(__file__).resolve().parents[1] / "data" / "referenzen.db"))

REF_PREFIX = "hornet-arc-"  # lesbare IDs: hornet-arc-0001, hornet-arc-0002, ...

# Spalten, in denen die Stichwortsuche sucht
SEARCH_FIELDS = ("refnr", "name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen",
                 "loesung", "sonstiges", "abteilung", "kritis", "themen")


@contextmanager
def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def set_meta(con, key: str, value: str) -> None:
    con.execute("INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value))


def get_meta(con, key: str) -> Optional[str]:
    row = con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def next_refnr(con) -> str:
    """Nächste freie Referenz-ID, z. B. hornet-arc-0008. Nummern werden nie wiederverwendet, auch nach dem Löschen."""
    last = int(get_meta(con, "refnr_last") or 0)
    used = con.execute("SELECT MAX(CAST(SUBSTR(refnr, ?) AS INTEGER)) FROM referenzen WHERE refnr LIKE ?",
                       (len(REF_PREFIX) + 1, REF_PREFIX + "%")).fetchone()[0] or 0
    nr = max(last, used) + 1
    set_meta(con, "refnr_last", str(nr))
    return f"{REF_PREFIX}{nr:04d}"


# ---------- Umwandlung Python <-> SQLite ----------
def row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["laufend"] = bool(d["laufend"])
    d["themen"] = [t for t in (d.get("themen") or "").split("; ") if t]
    return d


def to_db(value):
    """Python-Wert -> SQLite-Wert (bool als 0/1, Themenliste als "; "-Text)."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, list):
        return "; ".join(value)
    return value


def _legacy_volumen(rec: dict) -> dict:
    """Die alten Spalten volumenWert/volumenEinheit (in älteren Datenbanken NOT NULL) werden weiter befüllt."""
    if rec.get("volumenPT") is not None:
        return {"volumenWert": rec["volumenPT"], "volumenEinheit": "PT"}
    return {"volumenWert": rec.get("volumenEUR") or 0, "volumenEinheit": "EUR"}


# ---------- Lesen und Schreiben ----------
def fetch_all(con, q: Optional[str] = None, einheit: Optional[str] = None) -> list[dict]:
    """Alle Referenzen, neueste zuerst. `q`: Stichworte (alle müssen vorkommen), `einheit`: nur mit PT bzw. EUR."""
    sql, args = "SELECT * FROM referenzen WHERE 1=1", []
    if einheit:
        sql += " AND volumenPT IS NOT NULL" if einheit == "PT" else " AND volumenEUR IS NOT NULL"
    for term in (q or "").split():
        sql += " AND (" + " OR ".join(f"{f} LIKE ?" for f in SEARCH_FIELDS) + ")"
        args += [f"%{term}%"] * len(SEARCH_FIELDS)
    sql += " ORDER BY von DESC"
    return [row_to_dict(r) for r in con.execute(sql, args)]


def fetch_one(con, ref_id: str) -> Optional[dict]:
    row = con.execute("SELECT * FROM referenzen WHERE id = ?", (ref_id,)).fetchone()
    return row_to_dict(row) if row else None


def insert(con, data: dict, created: Optional[str] = None, lang: str = "de") -> dict:
    """Speichert eine neue Referenz (`data` wie ReferenzIn.model_dump(), Texte in der Sprache `lang`) und gibt sie mit ID zurück."""
    ts, ref_id = now(), uuid.uuid4().hex[:12]
    data = uebersetzung.eingabe(con, ref_id, {}, data, lang)
    rec = {"id": ref_id, "refnr": next_refnr(con), **data, "createdAt": created or ts, "updatedAt": ts}
    row = {**rec, **_legacy_volumen(rec)}
    con.execute(f"INSERT INTO referenzen ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                [to_db(v) for v in row.values()])
    return rec


def update(con, ref_id: str, data: dict, lang: str = "de", geaendert: Optional[list[str]] = None) -> Optional[dict]:
    """Überschreibt eine Referenz. None, wenn es die ID nicht gibt. `lang` und `geaendert`: siehe uebersetzung.eingabe."""
    con.execute("BEGIN IMMEDIATE")   # sonst könnte eine Übersetzung zwischen Lesen und Schreiben verloren gehen
    old = con.execute("SELECT * FROM referenzen WHERE id = ?", (ref_id,)).fetchone()
    if not old:
        return None
    data = uebersetzung.eingabe(con, ref_id, dict(old), data, lang, geaendert)
    rec = {**data, "updatedAt": now()}
    row = {**rec, **_legacy_volumen(rec)}
    con.execute(f"UPDATE referenzen SET {','.join(f'{k} = ?' for k in row)} WHERE id = ?",
                [to_db(v) for v in row.values()] + [ref_id])
    return {"id": ref_id, "refnr": old["refnr"] or "", **rec, "createdAt": old["createdAt"]}


def delete(con, ref_id: str) -> bool:
    """Löscht eine Referenz mit ihren Übersetzungen. False, wenn es die ID nicht gibt."""
    uebersetzung.loeschen(con, ref_id)
    return con.execute("DELETE FROM referenzen WHERE id = ?", (ref_id,)).rowcount > 0


# ---------- Abteilungskürzel ----------
def count_abteilungen(con) -> list[dict]:
    """Alle verwendeten Kürzel mit der Zahl der Referenzen."""
    rows = con.execute("SELECT abteilung, COUNT(*) FROM referenzen GROUP BY abteilung ORDER BY abteilung")
    return [{"kuerzel": kuerzel, "anzahl": anzahl} for kuerzel, anzahl in rows]


def rename_abteilung(con, alt: str, neu: str) -> int:
    """Benennt ein Kürzel in allen Referenzen um und gibt zurück, wie viele es waren."""
    return con.execute("UPDATE referenzen SET abteilung = ?, updatedAt = ? WHERE abteilung = ?",
                       (neu, now(), alt)).rowcount
