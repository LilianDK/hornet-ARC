"""SQLite-Speicher für die Projektreferenzen: Verbindung, Schema-Migration und Lese-/Schreibhilfen."""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("HORNET_DB", BASE_DIR.parent / "data" / "referenzen.db"))

REF_PREFIX = "hornet-arc-"  # lesbare IDs: hornet-arc-0001, hornet-arc-0002, ...

# Spalten, in denen die Stichwortsuche sucht
SEARCH_FIELDS = ("refnr", "name", "kunde", "von", "bis", "beschreibung", "situation", "herausforderungen",
                 "loesung", "sonstiges", "abteilung", "kritis", "themen")

_CREATE_TABLE = """CREATE TABLE IF NOT EXISTS referenzen (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kunde TEXT NOT NULL,
    von TEXT NOT NULL,
    bis TEXT NOT NULL DEFAULT '',
    laufend INTEGER NOT NULL DEFAULT 0,
    volumenWert REAL NOT NULL,
    volumenEinheit TEXT NOT NULL CHECK (volumenEinheit IN ('PT','EUR')),
    beschreibung TEXT NOT NULL,
    situation TEXT NOT NULL DEFAULT '',
    herausforderungen TEXT NOT NULL DEFAULT '',
    loesung TEXT NOT NULL DEFAULT '',
    sonstiges TEXT NOT NULL DEFAULT '',
    createdAt TEXT NOT NULL,
    updatedAt TEXT NOT NULL
)"""

# Spalten, die nach der ersten Version dazugekommen sind (werden bei Bedarf ergänzt)
_ADDED_COLUMNS = {
    "refnr": "TEXT",
    "abteilung": "TEXT NOT NULL DEFAULT ''",          # Abteilungskürzel (statt einer Ansprechperson)
    "sharepoint": "TEXT NOT NULL DEFAULT ''",
    "kritis": "TEXT NOT NULL DEFAULT 'Kein KRITIS'",
    "themen": "TEXT NOT NULL DEFAULT ''",             # "; "-getrennt gespeichert, in der API eine Liste
    "klassifizierung": "TEXT NOT NULL DEFAULT 'Intern'",
}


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


def init_db() -> None:
    """Legt die Datenbank an und bringt ältere Datenbanken auf den aktuellen Stand."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.execute(_CREATE_TABLE)
        cols = {r[1] for r in con.execute("PRAGMA table_info(referenzen)")}
        for name, definition in _ADDED_COLUMNS.items():
            if name not in cols:
                con.execute(f"ALTER TABLE referenzen ADD COLUMN {name} {definition}")
        if "ansprechpartner" in cols:  # Feld entfallen: keine personenbezogenen Daten mehr speichern
            try:
                con.execute("ALTER TABLE referenzen DROP COLUMN ansprechpartner")
            except sqlite3.OperationalError:
                con.execute("UPDATE referenzen SET ansprechpartner = ''")
        if "volumenPT" not in cols:  # Volumen: PT und EUR können beide angegeben werden
            con.execute("ALTER TABLE referenzen ADD COLUMN volumenPT REAL")
            con.execute("ALTER TABLE referenzen ADD COLUMN volumenEUR REAL")
            con.execute("UPDATE referenzen SET volumenPT = volumenWert WHERE volumenEinheit = 'PT'")
            con.execute("UPDATE referenzen SET volumenEUR = volumenWert WHERE volumenEinheit = 'EUR'")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_referenzen_refnr ON referenzen(refnr)")
        con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        # ältere IDs "REF-0001" -> "hornet-arc-0001"
        con.execute("UPDATE referenzen SET refnr = ? || SUBSTR(refnr, 5) WHERE refnr LIKE 'REF-%'", (REF_PREFIX,))
        for (rid,) in con.execute("SELECT id FROM referenzen WHERE refnr IS NULL OR refnr = '' ORDER BY createdAt, von").fetchall():
            con.execute("UPDATE referenzen SET refnr = ? WHERE id = ?", (next_refnr(con), rid))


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


def insert(con, data: dict, created: Optional[str] = None) -> dict:
    """Speichert eine neue Referenz (`data` wie ReferenzIn.model_dump()) und gibt sie mit ID zurück."""
    ts = now()
    rec = {"id": uuid.uuid4().hex[:12], "refnr": next_refnr(con), **data, "createdAt": created or ts, "updatedAt": ts}
    row = {**rec, **_legacy_volumen(rec)}
    con.execute(f"INSERT INTO referenzen ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                [to_db(v) for v in row.values()])
    return rec


def update(con, ref_id: str, data: dict) -> Optional[dict]:
    """Überschreibt eine Referenz. None, wenn es die ID nicht gibt."""
    old = con.execute("SELECT createdAt, refnr FROM referenzen WHERE id = ?", (ref_id,)).fetchone()
    if not old:
        return None
    rec = {**data, "updatedAt": now()}
    row = {**rec, **_legacy_volumen(rec)}
    con.execute(f"UPDATE referenzen SET {','.join(f'{k} = ?' for k in row)} WHERE id = ?",
                [to_db(v) for v in row.values()] + [ref_id])
    return {"id": ref_id, "refnr": old["refnr"] or "", **rec, "createdAt": old["createdAt"]}
