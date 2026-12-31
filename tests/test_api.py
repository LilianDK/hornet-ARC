"""Tests der REST-API und des Schemas gegen einen echten Server mit leerer Datenbank."""
import base64
import csv
import io
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

import uvicorn

from app import db, llm, schema
from app.main import app
from app.middleware import RootPathMiddleware, normalize_prefix

REFERENZ = {"name": "Projekt A", "kunde": "Kunde A", "von": "2024", "bis": "2024-05", "volumenPT": 1234.5,
            "abteilung": "ISEC", "beschreibung": "Kurz", "themen": ["Trustworthy AI"], "sharepoint": "https://x.example/a?b=1&c=2"}


class KeineWeiterleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for patch in (mock.patch.object(db, "DB_PATH", Path(tmp.name) / "test.db"), mock.patch.object(llm, "ENABLED", False),
                      mock.patch.dict("os.environ", HORNET_DEMO="0")):
            patch.start()
            self.addCleanup(patch.stop)
        self.server = uvicorn.Server(uvicorn.Config(RootPathMiddleware(app, "/hornet"), port=0, log_level="warning"))
        thread = threading.Thread(target=self.server.run, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 10)
        self.addCleanup(setattr, self.server, "should_exit", True)
        deadline = time.monotonic() + 10
        while not self.server.started:
            self.assertTrue(thread.is_alive() and time.monotonic() < deadline, "Server startet nicht")
            time.sleep(0.02)
        self.base = "http://127.0.0.1:%d" % self.server.servers[0].sockets[0].getsockname()[1]

    def call(self, method, path, body=None, lang=None):
        """(Status, Kopfzeilen, Inhalt); JSON wird gleich gelesen."""
        req = urllib.request.Request(self.base + path, method=method, headers={"Content-Type": "application/json", **({"X-Language": lang} if lang else {})},
                                     data=None if body is None else json.dumps(body).encode())
        try:
            r = urllib.request.build_opener(KeineWeiterleitung).open(req)
        except urllib.error.HTTPError as e:
            r = e
        with r:
            data = r.read()
        is_json = data and r.headers.get_content_type() == "application/json"
        return r.status, r.headers, json.loads(data) if is_json else data

    def anlegen(self, **werte):
        status, _, r = self.call("POST", "/api/referenzen", {**REFERENZ, **werte})
        self.assertEqual(status, 201)
        return r

    def test_anlegen_aendern_loeschen(self):
        r = self.anlegen()
        self.assertEqual(r["refnr"], "hornet-arc-0001")
        pfad = "/api/referenzen/" + r["id"]
        self.assertEqual(self.call("GET", pfad)[2], r)
        geaendert = self.call("PUT", pfad, {**REFERENZ, "laufend": True})[2]
        self.assertEqual((geaendert["bis"], geaendert["refnr"], geaendert["createdAt"]), ("", r["refnr"], r["createdAt"]))
        self.assertEqual(self.call("DELETE", pfad)[0], 204)
        for method, body in (("GET", None), ("PUT", REFERENZ), ("DELETE", None)):
            self.assertEqual(self.call(method, pfad, body)[0], 404)
        self.assertEqual(self.anlegen()["refnr"], "hornet-arc-0002")  # Nummern werden nicht wiederverwendet

    def test_ungueltige_eingaben(self):
        for werte in ({"von": "2024-13"}, {"bis": "2020"}, {"bis": ""}, {"volumenPT": None}, {"sharepoint": "ftp://x"},
                      {"kritis": "Unbekannt"}, {"name": " "}, {"beschreibung": "x" * 1501}):
            with self.subTest(werte):
                self.assertEqual(self.call("POST", "/api/referenzen", {**REFERENZ, **werte})[0], 422)

    def test_suche(self):
        self.anlegen()
        self.anlegen(name="Projekt B", volumenPT=None, volumenEUR=5)
        for query, namen in (("q=projekt%20isec", {"Projekt A", "Projekt B"}), ("q=projekt%20fehlt", set()),
                             ("einheit=EUR", {"Projekt B"})):
            self.assertEqual({r["name"] for r in self.call("GET", "/api/referenzen?" + query)[2]}, namen)

    def test_export_und_import(self):
        self.anlegen()
        rows = list(csv.reader(io.StringIO(self.call("GET", "/api/export.csv")[2].decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(dict(zip(*rows))["Volumen PT"], "1234,5")
        export = self.call("GET", "/api/export.json")[2]
        ergebnis = self.call("POST", "/api/import", [*export, {"name": "unvollständig"}])[2]
        self.assertEqual((ergebnis["importiert"], [f["index"] for f in ergebnis["fehler"]]), (1, [1]))

    def test_word_steckbriefe(self):
        a, b = self.anlegen(), self.anlegen(name="Projekt B")
        status, headers, einzeln = self.call("GET", f"/api/referenzen/{a['id']}/steckbrief.docx")
        self.assertEqual(status, 200)
        self.assertIn("hornet-arc-0001-Projekt-A.docx", headers["Content-Disposition"])
        text = zipfile.ZipFile(io.BytesIO(einzeln)).read("word/document.xml").decode()
        self.assertIn("1.234,5 PT", text)
        self.assertIn("2024 – 05/2024", text)
        alle = self.call("POST", "/api/steckbriefe.docx", {"ids": [b["id"], a["id"], b["id"], "fehlt"]})[2]
        text = zipfile.ZipFile(io.BytesIO(alle)).read("word/document.xml").decode()
        self.assertEqual(text.count('w:type="page"'), 1)
        self.assertLess(text.index("Projekt A"), text.index("Projekt B"))
        self.assertEqual(self.call("POST", "/api/steckbriefe.docx", {"ids": ["fehlt"]})[0], 404)

    def test_abteilung_umbenennen(self):
        self.anlegen()
        pfad = "/api/pflege/abteilung-umbenennen"
        self.assertEqual(self.call("POST", pfad, {"alt": "ISEC", "neu": " SEC "})[2], {"geaendert": 1})
        self.assertEqual(self.call("GET", "/api/pflege/abteilungen")[2], [{"kuerzel": "SEC", "anzahl": 1}])
        self.assertEqual(self.call("POST", pfad, {"alt": "SEC", "neu": " "})[0], 422)

    def test_ohne_llm(self):
        self.assertFalse(self.call("GET", "/api/llm-status")[2]["aktiv"])
        self.assertEqual(self.call("POST", "/api/korrektur", {"text": "teh"})[2], {"korrigiert": None, "verfuegbar": False})
        kaputt = base64.b64encode(b"x").decode()
        for name, inhalt, status in (("a.docx", kaputt, 422), ("a.txt", kaputt, 422), ("a.docx", "%", 400)):
            body = {"dateiname": name, "inhalt_base64": inhalt}
            self.assertEqual(self.call("POST", "/api/dokument-auslesen", body)[0], status)

    def test_unterpfad(self):
        status, headers, _ = self.call("GET", "/hornet?x=1")
        self.assertEqual((status, headers["Location"]), (307, "/hornet/?x=1"))
        for prefix in ("", "/hornet"):
            self.assertEqual(self.call("GET", prefix + "/api/health")[2]["status"], "ok")
            status, headers, _ = self.call("GET", prefix + "/static/js/app.js")
            self.assertEqual((status, headers["Cache-Control"]), (200, "no-cache"))
            self.assertIn(b"static/js/app.js", self.call("GET", prefix + "/")[2])
        self.assertEqual(self.call("GET", "/hornetx")[0], 404)
        self.assertEqual([normalize_prefix(v) for v in ("", "/", "hornet/", "/a/b")], ["", "", "/hornet", "/a/b"])


class SchemaTest(unittest.TestCase):
    def test_alte_datenbank(self):
        """Datenbank der ersten Version: ein Volumen mit Einheit, IDs "REF-…", Ansprechperson."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with mock.patch.object(db, "DB_PATH", Path(tmp.name) / "alt.db"):
            con = sqlite3.connect(db.DB_PATH)
            con.execute(schema._CREATE_TABLE)
            con.execute("ALTER TABLE referenzen ADD COLUMN refnr TEXT")
            con.execute("ALTER TABLE referenzen ADD COLUMN ansprechpartner TEXT")
            for rid, einheit, refnr in (("a", "PT", "REF-0003"), ("b", "EUR", None)):
                con.execute("INSERT INTO referenzen (id, name, kunde, von, volumenWert, volumenEinheit, beschreibung, createdAt, "
                            "updatedAt, refnr, ansprechpartner) VALUES (?, 'N', 'K', '2020', 7, ?, 'B', '', '', ?, 'Person')",
                            (rid, einheit, refnr))
            con.commit()
            con.close()
            for _ in range(2):  # ein zweiter Start ändert nichts mehr
                schema.init_db()
                with db.connect() as con:
                    a, b = db.fetch_one(con, "a"), db.fetch_one(con, "b")
                self.assertEqual((a["refnr"], a["volumenPT"], a["volumenEUR"]), ("hornet-arc-0003", 7, None))
                self.assertEqual((b["refnr"], b["volumenPT"], b["volumenEUR"]), ("hornet-arc-0004", None, 7))
                self.assertNotIn("Person", a.values())


if __name__ == "__main__":
    unittest.main()
