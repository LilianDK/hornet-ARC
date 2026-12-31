"""Übersetzung der Eingaben: Regeln in bilingual.py und Speicher in uebersetzung.py, ohne echtes Modell."""
from app import bilingual, db, schema, uebersetzung

from .test_api import REFERENZ, ApiTest as Basis

DE = "Der Kunde betreibt 120 Server in zwei Rechenzentren."
EN = "The customer runs 120 servers in two data centres."
EN2 = "The customer has moved all 120 servers to one site."
DE2 = "Der Kunde hat alle 120 Server an einen Standort verlegt."
ANTWORTEN = {DE: EN, EN2: DE2}


def modell(prompt):
    return ANTWORTEN[prompt.split("<text>\n", 2)[-1].rsplit("\n</text>", 1)[0]]


class UebersetzungTest(Basis):
    def setUp(self):
        super().setUp()
        self.arbeiter = bilingual.Worker(uebersetzung.Speicher(), modell, lambda: "testmodell")

    def holen(self, ref_id, lang):
        return self.call("GET", f"/api/referenzen/{ref_id}", lang=lang)[2]

    def test_beide_richtungen(self):
        r = self.anlegen(beschreibung="Kurz", situation=DE)
        self.assertEqual(r["uebersetzung"], {"beschreibung": {"source": "de", "state": "same"}, "situation": {"source": "de", "state": "pending"}})
        self.assertEqual(self.holen(r["id"], "en")["situation"], DE)   # noch keine Übersetzung: das Original
        self.assertEqual(self.arbeiter.run_once(), 1)
        self.assertEqual((self.holen(r["id"], "en")["situation"], self.holen(r["id"], "de")["situation"]), (EN, DE))

        neu = {**REFERENZ, "situation": EN2, "geaendert": ["situation"]}
        r = self.call("PUT", f"/api/referenzen/{r['id']}", neu, lang="en")[2]
        self.assertEqual((r["situation"], r["uebersetzung"]["situation"]), (EN2, {"source": "en", "state": "pending"}))
        self.assertEqual(self.holen(r["id"], "de")["situation"], DE)   # bis zur Übersetzung bleibt die alte Fassung stehen
        self.assertEqual(self.arbeiter.run_once(), 1)
        self.assertEqual(self.holen(r["id"], "de")["situation"], DE2)
        self.assertEqual(self.arbeiter.run_once(), 0)                  # eine Übersetzung löst keine weitere aus
        self.assertEqual(self.holen(r["id"], "en")["situation"], EN2)

        log = self.call("GET", f"/api/referenzen/{r['id']}/uebersetzungen")[2]
        self.assertEqual([(e["source"], e["de"], e["en"], e["model"], e["prompt_version"]) for e in log],
                         [("en", DE2, EN2, "testmodell", "1"), ("de", DE, EN, "testmodell", "1")])

    def test_unveraenderte_texte_bleiben(self):
        r = self.anlegen(situation=DE)
        self.arbeiter.run_once()
        # Das englische Formular war schon offen, bevor die Übersetzung fertig wurde, und zeigt noch den deutschen Text
        self.call("PUT", f"/api/referenzen/{r['id']}", {**REFERENZ, "situation": DE, "geaendert": []}, lang="en")
        self.assertEqual((self.holen(r["id"], "en")["situation"], self.holen(r["id"], "de")["situation"]), (EN, DE))
        self.assertEqual(self.arbeiter.run_once(), 0)
        lang = self.call("PUT", f"/api/referenzen/{r['id']}", {**REFERENZ, "beschreibung": "x" * 1600, "geaendert": []}, lang="en")
        self.assertEqual((lang[0], lang[2]["beschreibung"]), (200, "Kurz"))

    def test_englisch_angelegt(self):
        r = self.call("POST", "/api/referenzen", {**REFERENZ, "situation": EN2}, lang="en")[2]
        self.assertEqual(self.holen(r["id"], "de")["situation"], EN2)
        self.arbeiter.run_once()
        self.assertEqual((self.holen(r["id"], "de")["situation"], self.holen(r["id"], "en")["situation"]), (DE2, EN2))

    def test_ohne_modell_und_spaeter_nachgeholt(self):
        r = self.anlegen(situation=DE)
        ohne = bilingual.Worker(uebersetzung.Speicher(), lambda prompt: None, lambda: "testmodell")
        self.assertEqual(ohne.run_once(), 0)
        self.assertEqual(self.holen(r["id"], "en")["uebersetzung"]["situation"]["state"], "pending")
        self.assertEqual(self.arbeiter.run_once(), 1)

    def test_waehrend_der_uebersetzung_geaendert(self):
        r = self.anlegen(situation=DE)

        def langsam(prompt):
            self.call("PUT", f"/api/referenzen/{r['id']}", {**REFERENZ, "situation": ""})
            return EN
        self.assertEqual(bilingual.Worker(uebersetzung.Speicher(), langsam, lambda: "m").run_once(), 0)
        self.assertEqual(self.holen(r["id"], "en")["situation"], "")

    def test_loeschen_nimmt_uebersetzungen_mit(self):
        r = self.anlegen(situation=DE)
        self.arbeiter.run_once()
        self.call("DELETE", f"/api/referenzen/{r['id']}")
        with db.connect() as con:
            self.assertEqual([con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("uebersetzungen", "uebersetzungsprotokoll")], [0, 0])

    def test_bestand_wird_nachgetragen(self):
        r = self.anlegen(situation=DE)
        with db.connect() as con:
            con.execute("DELETE FROM uebersetzungen")
        schema.init_db()
        self.assertEqual(self.arbeiter.run_once(), 1)
        self.assertEqual(self.holen(r["id"], "en")["situation"], EN)

    def test_unpassende_antworten(self):
        for antwort in ("", "x" * 1000, "The customer runs some servers in two data centres."):
            with self.subTest(antwort[:20]):
                self.assertEqual(bilingual.translate(lambda p: antwort, DE, "de"), "")
        self.assertEqual(bilingual.translate(lambda p: f"<text>\n{EN}\n</text>", DE, "de"), EN)

    def test_serverprotokoll_ohne_inhalt(self):
        self.anlegen(situation=DE)
        with self.assertLogs("translation", "INFO") as zeilen:
            self.arbeiter.run_once()
        text = "\n".join(zeilen.output)
        self.assertIn("de->en model=testmodell prompt=1", text)
        self.assertNotIn("Kunde", text)
        self.assertNotIn("customer", text)


# Die Tests der Basisklasse laufen schon in test_api.py
for name in dir(Basis):
    if name.startswith("test_"):
        setattr(UebersetzungTest, name, None)
del Basis
