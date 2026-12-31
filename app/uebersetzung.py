"""Beide Sprachen der Referenztexte: Speicher in SQLite und Verbindung zum lokalen LLM. Die Regeln stehen in bilingual.py.

Die Spalten in `referenzen` behalten die deutsche Fassung. Suche, Export und Word-Steckbrief lesen dort weiter."""
from __future__ import annotations

from . import bilingual, llm

# Projektname, Auftraggeber, Kürzel und Links gehören nicht dazu: Namen und Kennungen werden nicht übersetzt
FELDER = ("beschreibung", "situation", "herausforderungen", "loesung", "sonstiges")
_SPALTEN = ("source", "de", "en", "state", "hash", "model", "prompt_version", "user", "at")

TABELLEN = ("""CREATE TABLE IF NOT EXISTS uebersetzungen (
    ref_id TEXT NOT NULL,  -- Kennung der Referenz
    feld TEXT NOT NULL,  -- Name des Textfelds, z. B. situation
    source TEXT NOT NULL,  -- Sprache, in der ein Mensch zuletzt geschrieben hat: de oder en
    de TEXT NOT NULL,  -- deutsche Fassung
    en TEXT NOT NULL,  -- englische Fassung, leer oder veraltet, solange state = pending
    state TEXT NOT NULL,  -- pending = Übersetzung ausstehend, translated = übersetzt, same = in beiden Sprachen gleich
    hash TEXT NOT NULL,  -- Prüfsumme der Quelle, zu der die Übersetzung gehört
    model TEXT NOT NULL,  -- Modell, das übersetzt hat
    prompt_version TEXT NOT NULL,  -- Version der Anweisung an das Modell
    user TEXT NOT NULL,  -- wer den Text geschrieben hat, leer ohne Anmeldung
    at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung oder Übersetzung
    PRIMARY KEY (ref_id, feld)
)""", """CREATE TABLE IF NOT EXISTS uebersetzungsprotokoll (
    nr INTEGER PRIMARY KEY,  -- laufende Nummer
    ref_id TEXT NOT NULL,  -- Kennung der Referenz
    feld TEXT NOT NULL,  -- Name des Textfelds
    source TEXT NOT NULL,  -- Richtung: Sprache der Quelle, übersetzt wurde in die andere
    de TEXT NOT NULL,  -- deutsche Fassung zu diesem Zeitpunkt
    en TEXT NOT NULL,  -- englische Fassung zu diesem Zeitpunkt
    model TEXT NOT NULL,  -- Modell, das übersetzt hat
    prompt_version TEXT NOT NULL,  -- Version der Anweisung an das Modell
    user TEXT NOT NULL,  -- wer die Quelle geschrieben hat, leer ohne Anmeldung
    at TEXT NOT NULL  -- Zeitpunkt der Übersetzung
)""")


def eintraege(con, ref_id: str | None = None) -> dict[str, dict[str, dict]]:
    """Referenz -> Feld -> Eintrag."""
    sql, args = ("SELECT * FROM uebersetzungen", ()) if ref_id is None else ("SELECT * FROM uebersetzungen WHERE ref_id = ?", (ref_id,))
    gefunden: dict[str, dict[str, dict]] = {}
    for row in con.execute(sql, args):
        gefunden.setdefault(row["ref_id"], {})[row["feld"]] = {k: row[k] for k in _SPALTEN}
    return gefunden


def _speichern(con, ref_id: str, feld: str, e: dict) -> None:
    con.execute(f"INSERT OR REPLACE INTO uebersetzungen (ref_id, feld, {', '.join(_SPALTEN)}) VALUES ({', '.join('?' * (len(_SPALTEN) + 2))})",
                [ref_id, feld, *(e[k] for k in _SPALTEN)])


def eingabe(con, ref_id: str, alt: dict, neu: dict, lang: str, geaendert: list[str] | None = None) -> dict:
    """Merkt sich die Texte aus `neu` als Quelle in der Sprache `lang` und gibt `neu` so zurück, wie es in `referenzen` gehört.

    `geaendert`: Felder, die jemand im Formular wirklich geändert hat. Ohne Angabe zählt der Vergleich mit dem bisher gezeigten Text."""
    bisher, ergebnis = eintraege(con, ref_id).get(ref_id, {}), dict(neu)
    for feld in FELDER:
        gespeichert = alt.get(feld) or ""
        e = None if geaendert is not None and feld not in geaendert else bilingual.changed(bisher.get(feld), gespeichert, neu[feld], lang)
        if e is None:
            ergebnis[feld] = gespeichert
        elif not neu[feld]:
            con.execute("DELETE FROM uebersetzungen WHERE ref_id = ? AND feld = ?", (ref_id, feld))
        else:
            _speichern(con, ref_id, feld, e)
            ergebnis[feld] = bilingual.stored_text(e)
    return ergebnis


def in_sprache(refs: list[dict], alle: dict[str, dict[str, dict]], lang: str) -> list[dict]:
    """Referenzen mit den Texten in der Sprache `lang` und dem Stand der Übersetzung je Feld."""
    return [{**r, **{f: bilingual.shown_text(e, r[f], lang) for f, e in alle.get(r["id"], {}).items()},
             "uebersetzung": {f: bilingual.summary(e) for f, e in alle.get(r["id"], {}).items()}} for r in refs]


def loeschen(con, ref_id: str) -> None:
    for tabelle in ("uebersetzungen", "uebersetzungsprotokoll"):
        con.execute(f"DELETE FROM {tabelle} WHERE ref_id = ?", (ref_id,))


def protokoll(con, ref_id: str) -> list[dict]:
    """Alle Übersetzungen einer Referenz, neueste zuerst."""
    return [dict(row) for row in con.execute("SELECT feld, source, de, en, model, prompt_version, user, at FROM uebersetzungsprotokoll "
                                             "WHERE ref_id = ? ORDER BY nr DESC", (ref_id,))]


def nachtragen(con) -> None:
    """Texte aus der Zeit vor dieser Funktion zählen als deutsch, ihre englische Fassung wird nachgeholt."""
    for feld in FELDER:
        for ref_id, text in con.execute(f"SELECT id, {feld} FROM referenzen WHERE {feld} != '' AND id NOT IN "
                                        "(SELECT ref_id FROM uebersetzungen WHERE feld = ?)", (feld,)).fetchall():
            _speichern(con, ref_id, feld, bilingual.adopted(text))


class Speicher:
    def pending(self):
        from . import db   # db.py braucht diese Datei schon beim Laden
        with db.connect() as con:
            rows = con.execute("SELECT * FROM uebersetzungen WHERE state = ? ORDER BY at", (bilingual.PENDING,)).fetchall()
        return [(f"referenzen/{r['ref_id']}/{r['feld']}", {k: r[k] for k in _SPALTEN}) for r in rows]

    def finish(self, place: str, e: dict) -> bool:
        from . import db
        _, ref_id, feld = place.split("/")
        with db.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            stand = con.execute("SELECT hash FROM uebersetzungen WHERE ref_id = ? AND feld = ?", (ref_id, feld)).fetchone()
            if not stand or stand["hash"] != e["hash"]:
                return False   # inzwischen geändert oder gelöscht
            _speichern(con, ref_id, feld, e)
            con.execute(f"UPDATE referenzen SET {feld} = ? WHERE id = ?", (bilingual.stored_text(e), ref_id))
            con.execute("INSERT INTO uebersetzungsprotokoll (ref_id, feld, source, de, en, model, prompt_version, user, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (ref_id, feld, *(e[k] for k in ("source", "de", "en", "model", "prompt_version", "user", "at"))))
        return True


arbeiter = bilingual.Worker(Speicher(), lambda prompt: llm.generate(prompt, name="uebersetzung"), lambda: llm.LLM_MODEL)
