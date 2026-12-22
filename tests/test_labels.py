"""Backend und Oberfläche führen dieselben Auswahllisten und Feldlängen. Hier fällt auf, wenn sie auseinanderlaufen."""
import json
import re
import unittest
from pathlib import Path

from app import labels

STATIC = Path(labels.__file__).parent / "static"


class LabelsTest(unittest.TestCase):
    def test_auswahllisten(self):
        js = (STATIC / "js" / "config.js").read_text(encoding="utf-8")
        for name in ("KRITIS", "KEIN_KRITIS", "THEMEN", "KLASSIFIZIERUNGEN", "STANDARD_KLASSIFIZIERUNG"):
            wert = json.loads(re.search(rf"export const {name} = (.*?);", js, re.S)[1])
            self.assertEqual(tuple(wert) if isinstance(wert, list) else wert, getattr(labels, name))

    def test_feldlaengen(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        for name, laenge in labels.MAX_LAENGE.items():
            self.assertRegex(html, rf'id="f_{name}" maxlength="{laenge}"')


if __name__ == "__main__":
    unittest.main()
