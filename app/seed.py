"""Fiktive Beispielreferenzen (demo_data.py) in die Datenbank übernehmen."""
from __future__ import annotations

from .db import connect, get_meta, insert, set_meta
from .demo_data import DEMO_PREFIX, DEMO_REFERENZEN, DEMO_VERSION, MARKER
from .labels import KEIN_KRITIS, STANDARD_KLASSIFIZIERUNG
from .models import ReferenzIn

# Felder, die bei früher gespeicherten Beispielreferenzen nachgetragen werden, solange sie noch den Standardwert haben
_NACHTRAGEN = (
    ("klassifizierung", STANDARD_KLASSIFIZIERUNG),
    ("abteilung", ""),
    ("sharepoint", ""),
)


def _update_demo_labels(con) -> None:
    """Beispielreferenzen von vor der Einführung der Labels bekommen die Werte aus demo_data.py."""
    for d in DEMO_REFERENZEN:
        con.execute(
            "UPDATE referenzen SET kritis = ?, themen = ? WHERE name = ? AND sonstiges = ? "
            "AND kritis = ? AND themen = ''",
            (d["kritis"], "; ".join(d["themen"]), d["name"], MARKER, KEIN_KRITIS))
        for feld, standard in _NACHTRAGEN:
            if d.get(feld):
                con.execute(f"UPDATE referenzen SET {feld} = ? WHERE name = ? AND sonstiges = ? AND {feld} = ?",
                            (d[feld], d["name"], MARKER, standard))


def seed_demo() -> int:
    """Fügt fehlende Beispielreferenzen hinzu und gibt zurück, wie viele es waren.

    Jede DEMO_VERSION wird einmal angewendet. Eine später gelöschte Beispielreferenz kommt nicht wieder."""
    with connect() as con:
        # früher gespeicherte Beispielreferenzen bekommen das Präfix "DUMMY" im Projektnamen
        con.execute("UPDATE referenzen SET name = ? || name WHERE sonstiges = ? AND name NOT LIKE ?",
                    (DEMO_PREFIX, MARKER, DEMO_PREFIX + "%"))
        _update_demo_labels(con)
        version = get_meta(con, "demo_version")
        if version and int(version) >= DEMO_VERSION:
            return 0
        vorhanden = {r[0] for r in con.execute("SELECT name FROM referenzen WHERE sonstiges = ?", (MARKER,))}
        neu = 0
        for d in DEMO_REFERENZEN:
            created = d["angelegt"] + "T09:00:00+00:00"
            if d["name"] in vorhanden:  # früher gespeichert: bekommt sein verteiltes Anlagedatum
                con.execute("UPDATE referenzen SET createdAt = ? WHERE name = ? AND sonstiges = ?",
                            (created, d["name"], MARKER))
                continue
            insert(con, ReferenzIn(**d).model_dump(), created)
            neu += 1
        set_meta(con, "demo_version", str(DEMO_VERSION))
    return neu
