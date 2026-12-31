"""Schema der SQLite-Datenbank: Anlegen und Migration älterer Datenbanken."""
from __future__ import annotations

import sqlite3

from . import db, uebersetzung

_CREATE_TABLE = """CREATE TABLE IF NOT EXISTS referenzen (
    id TEXT PRIMARY KEY,  -- zufällige interne Kennung
    name TEXT NOT NULL,  -- Projektname
    kunde TEXT NOT NULL,  -- Auftraggeber
    von TEXT NOT NULL,  -- Beginn des Projekts als JJJJ-MM oder JJJJ
    bis TEXT NOT NULL DEFAULT '',  -- Ende des Projekts als JJJJ-MM oder JJJJ, leer bei laufenden Projekten
    laufend INTEGER NOT NULL DEFAULT 0,  -- 1 = Projekt läuft noch
    volumenWert REAL NOT NULL,  -- Volumen im älteren Format, die Einheit steht in volumenEinheit
    volumenEinheit TEXT NOT NULL CHECK (volumenEinheit IN ('PT','EUR')),  -- Einheit zu volumenWert: Personentage oder Euro
    beschreibung TEXT NOT NULL,  -- kurze Projektbeschreibung
    situation TEXT NOT NULL DEFAULT '',  -- Ausgangssituation des Kunden
    herausforderungen TEXT NOT NULL DEFAULT '',  -- Herausforderungen im Projekt
    loesung TEXT NOT NULL DEFAULT '',  -- Lösung, die im Projekt umgesetzt wurde
    sonstiges TEXT NOT NULL DEFAULT '',  -- weitere Angaben
    createdAt TEXT NOT NULL,  -- Zeitpunkt, zu dem die Referenz angelegt wurde
    updatedAt TEXT NOT NULL  -- Zeitpunkt der letzten Änderung
)"""

# Spalten, die nach der ersten Version dazugekommen sind (werden bei Bedarf ergänzt)
_ADDED_COLUMNS = {
    "refnr": "TEXT",                                  # lesbare Nummer, z. B. hornet-arc-0001, wird nie wiederverwendet
    "abteilung": "TEXT NOT NULL DEFAULT ''",          # Abteilungskürzel (statt einer Ansprechperson)
    "sharepoint": "TEXT NOT NULL DEFAULT ''",         # Link zur Projektablage in SharePoint
    "kritis": "TEXT NOT NULL DEFAULT 'Kein KRITIS'",  # KRITIS-Sektor, genau einer je Referenz
    "themen": "TEXT NOT NULL DEFAULT ''",             # Themen des Projekts, "; "-getrennt gespeichert, in der API eine Liste
    "klassifizierung": "TEXT NOT NULL DEFAULT 'Intern'",  # Informationsklassifizierung nach Schutzbedarf
}


def init_db() -> None:
    """Legt die Datenbank an und bringt ältere Datenbanken auf den aktuellen Stand."""
    db.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db.connect() as con:
        con.execute(_CREATE_TABLE)
        vorhanden = {r[1] for r in con.execute("PRAGMA table_info(referenzen)")}
        _add_columns(con, vorhanden)
        _drop_ansprechpartner(con, vorhanden)
        _split_volumen(con, vorhanden)
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_referenzen_refnr ON referenzen(refnr)")
        con.execute("""CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,  -- Name des Werts, z. B. refnr_last
            value TEXT NOT NULL  -- Wert, z. B. die zuletzt vergebene Nummer
        )""")
        _migrate_refnr(con)
        for tabelle in uebersetzung.TABELLEN:
            con.execute(tabelle)
        uebersetzung.nachtragen(con)


def _add_columns(con, vorhanden: set[str]) -> None:
    for name, definition in _ADDED_COLUMNS.items():
        if name not in vorhanden:
            con.execute(f"ALTER TABLE referenzen ADD COLUMN {name} {definition}")


def _drop_ansprechpartner(con, vorhanden: set[str]) -> None:
    """Feld entfallen: keine personenbezogenen Daten mehr speichern."""
    if "ansprechpartner" not in vorhanden:
        return
    try:
        con.execute("ALTER TABLE referenzen DROP COLUMN ansprechpartner")
    except sqlite3.OperationalError:  # SQLite vor 3.35 kann keine Spalten löschen
        con.execute("UPDATE referenzen SET ansprechpartner = ''")


def _split_volumen(con, vorhanden: set[str]) -> None:
    """Aus einem Wert mit Einheit werden zwei Spalten, weil PT und EUR beide angegeben werden können."""
    if "volumenPT" in vorhanden:
        return
    for einheit in ("PT", "EUR"):
        con.execute(f"ALTER TABLE referenzen ADD COLUMN volumen{einheit} REAL")
        con.execute(f"UPDATE referenzen SET volumen{einheit} = volumenWert WHERE volumenEinheit = ?", (einheit,))


def _migrate_refnr(con) -> None:
    """Ältere IDs "REF-0001" werden zu "hornet-arc-0001", Referenzen ohne ID bekommen eine."""
    con.execute("UPDATE referenzen SET refnr = ? || SUBSTR(refnr, 5) WHERE refnr LIKE 'REF-%'", (db.REF_PREFIX,))
    ohne = con.execute("SELECT id FROM referenzen WHERE refnr IS NULL OR refnr = '' ORDER BY createdAt, von").fetchall()
    for (rid,) in ohne:
        con.execute("UPDATE referenzen SET refnr = ? WHERE id = ?", (db.next_refnr(con), rid))
