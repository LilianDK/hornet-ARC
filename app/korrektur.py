"""Live typo and spelling correction with the local LLM (see llm.py)."""
from __future__ import annotations

from .llm import generate

PROMPT = """Du bist ein Korrektor. Korrigiere im folgenden Text ausschließlich Tippfehler, Rechtschreibfehler, \
Grammatikfehler und Zeichensetzung. Ändere keine Formulierungen, keinen Inhalt, keine Fachbegriffe, \
keine Namen und keine Abkürzungen. Behalte Zeilenumbrüche bei. Ist der Text fehlerfrei, gib ihn unverändert zurück. \
Antworte nur mit dem Text selbst, ohne Anführungszeichen, ohne Erklärung.

Text:
{text}"""


def korrigiere(text: str) -> str | None:
    """Corrected text, or None if the LLM is switched off, unreachable or answers implausibly."""
    return korrigiere_mit_status(text)[0]


def korrigiere_mit_status(text: str) -> tuple[str | None, bool]:
    """(corrected text or None, whether the LLM answered at all)."""
    if not text.strip():
        return None, True
    answer = generate(PROMPT.format(text=text), timeout=90, name="korrektur")
    if answer is None:
        return None, False
    answer = answer.strip().strip('"„“')
    # keep the user's leading/trailing whitespace; ignore answers that rewrote the text
    if not answer or abs(len(answer) - len(text.strip())) > max(12, 0.25 * len(text.strip())):
        return None, True
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead + answer + trail, True
