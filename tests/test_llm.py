"""Tests für die Anbindung des lokalen LLM, gegen einen kleinen nachgebauten OpenAI-kompatiblen Server."""
import json
import ssl
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from app import dokument, llm


class FakeServer(BaseHTTPRequestHandler):
    key = ""                 # erwarteter API-Key
    json_object = True       # kennt der Server response_format json_object?
    content = "ok"
    requests: list = []

    def _reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self):
        if self.key and self.headers.get("Authorization") != f"Bearer {self.key}":
            self._reply(401, {"error": "unauthorized"})
            return False
        return True

    def do_GET(self):
        if self._allowed():
            self._reply(200, {"data": [{"id": "testmodell:latest"}]})

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not self._allowed():
            return
        type(self).requests.append((self.path, payload))
        if "response_format" in payload and not self.json_object:
            return self._reply(400, {"error": "response_format.type must be json_schema or text"})
        self._reply(200, {"choices": [{"message": {"content": self.content}}], "usage": {}})

    def log_message(self, *args):
        pass


class LlmTest(unittest.TestCase):
    def setUp(self):
        self.handler = type("Handler", (FakeServer,), {"requests": []})
        self.server = HTTPServer(("127.0.0.1", 0), self.handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.configure(LLM_URL=llm.base_url(f"127.0.0.1:{self.server.server_port}"), LLM_MODEL="testmodell",
                       API_KEY="", ENABLED=True)

    def configure(self, **values):
        p = mock.patch.multiple(llm, **values)
        p.start()
        self.addCleanup(p.stop)

    def test_base_url(self):
        for value, expected in (("", "http://localhost:11434/v1"), ("localhost:1234", "http://localhost:1234/v1"),
                                ("http://llm:8000/v1/", "http://llm:8000/v1"),
                                ("http://llm/v1/chat/completions", "http://llm/v1")):
            self.assertEqual(llm.base_url(value), expected)

    def test_zertifikat_wird_nur_auf_wunsch_nicht_geprueft(self):
        for value in ("", "1", "true"):
            self.assertIsNone(llm.tls_context(value))
        for value in ("0", "false", "False"):
            self.assertEqual(llm.tls_context(value).verify_mode, ssl.CERT_NONE)

    def test_generate_and_status(self):
        self.assertEqual(llm.generate("Hallo"), "ok")
        path, payload = self.handler.requests[0]
        self.assertEqual((path, payload["model"]), ("/v1/chat/completions", "testmodell"))
        self.assertTrue(llm.status()["modell_vorhanden"])

    def test_think_block_is_removed(self):
        self.handler.content = "<think>\nhm\n</think>\n\nAntwort"
        self.assertEqual(llm.generate("x"), "Antwort")

    def test_api_key(self):
        self.handler.key = "geheim"
        with self.assertLogs("hornet.llm", "WARNING"):
            self.assertIsNone(llm.generate("x"))
        self.assertTrue(llm.status()["zugriff_verweigert"])
        self.configure(API_KEY="geheim")
        self.assertEqual(llm.generate("x"), "ok")
        self.assertFalse(llm.status()["zugriff_verweigert"])

    def test_document_without_json_mode_support(self):
        self.handler.json_object = False
        self.handler.content = 'Hier:\n```json\n{"name": "Projekt X", "von": "2024-05", "themen": ["Unbekannt"]}\n```'
        with mock.patch.object(dokument, "dokument_text", return_value="Text"):
            felder = dokument.felder_aus_dokument("a.pdf", b"")
        self.assertEqual(felder, {"name": "Projekt X", "von": "2024-05", "laufend": False, "themen": []})
        self.assertEqual(len(self.handler.requests), 2)
        self.assertIn("Schreibe auf Deutsch.", str(self.handler.requests[-1]))
        with mock.patch.object(dokument, "dokument_text", return_value="Text"):
            dokument.felder_aus_dokument("a.pdf", b"", "en")
        self.assertIn("Schreibe auf Englisch.", str(self.handler.requests[-1]))

    def test_unusable_document_answer(self):
        self.handler.content = "Das kann ich nicht."
        with mock.patch.object(dokument, "dokument_text", return_value="Text"):
            with self.assertRaises(dokument.DokumentFehler):
                dokument.felder_aus_dokument("a.pdf", b"")

    def test_off_or_unreachable(self):
        self.configure(ENABLED=False)
        self.assertIsNone(llm.generate("x"))
        self.assertFalse(llm.status()["aktiv"])
        self.configure(ENABLED=True, LLM_URL="http://127.0.0.1:1/v1")
        with self.assertLogs("hornet.llm", "WARNING"):
            self.assertIsNone(llm.generate("x", timeout=3))
        self.assertFalse(llm.status()["erreichbar"])


if __name__ == "__main__":
    unittest.main()
