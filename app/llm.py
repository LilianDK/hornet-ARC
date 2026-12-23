"""Access to a locally hosted LLM through the OpenAI-compatible API (no public cloud).

Works with Ollama, LM Studio, vLLM, llama.cpp and other servers that offer /v1/chat/completions.

Configuration (environment or .env file):
    HORNET_LLM_URL      base URL of the server, default http://localhost:11434 (Ollama); "/v1" is optional
    HORNET_LLM_MODEL    model name, default gemma4
    HORNET_LLM_API_KEY  only if the server asks for a key (sent as "Authorization: Bearer ...")
    HORNET_LLM_VERIFY_TLS=0  accept any certificate, only for self-signed ones in the own network
    HORNET_LLM=0        switch all LLM features off
    HORNET_LLM_TIMEOUT  seconds per request, default 120
"""
from __future__ import annotations

import json
import logging
import os
import re
import ssl
import threading
import urllib.error
import urllib.request

from . import tracing

log = logging.getLogger("hornet.llm")

DEFAULT_URL = "http://localhost:11434"


def base_url(value: str) -> str:
    """Normalized API base, e.g. "localhost:1234" -> "http://localhost:1234/v1"."""
    url = value.strip().rstrip("/") or DEFAULT_URL
    if "://" not in url:
        url = "http://" + url
    url = url.removesuffix("/chat/completions")
    return url if url.endswith("/v1") else url + "/v1"


def tls_context(value: str) -> ssl.SSLContext | None:
    """None = normal certificate check; "0"/"false" switches the check off."""
    if value.strip().lower() not in ("0", "false", "no", "off"):
        return None
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


LLM_URL = base_url(os.environ.get("HORNET_LLM_URL", ""))
LLM_MODEL = os.environ.get("HORNET_LLM_MODEL", "").strip() or "gemma4"
API_KEY = os.environ.get("HORNET_LLM_API_KEY", "").strip()
ENABLED = os.environ.get("HORNET_LLM", "1").strip() != "0"
TIMEOUT = float(os.environ.get("HORNET_LLM_TIMEOUT", "").strip() or 120)
TLS_CONTEXT = tls_context(os.environ.get("HORNET_LLM_VERIFY_TLS", ""))

_ERRORS = (urllib.error.URLError, TimeoutError, OSError, ValueError, LookupError, TypeError, AttributeError)


def _request(path: str, payload: dict | None, timeout: float) -> dict:
    """GET (payload None) or POST JSON to the LLM server."""
    req = urllib.request.Request(LLM_URL + path, data=None if payload is None else json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    if API_KEY:
        req.add_unredirected_header("Authorization", f"Bearer {API_KEY}")
    with urllib.request.urlopen(req, timeout=timeout, context=TLS_CONTEXT) as r:
        return json.loads(r.read())


def _chat(prompt: str, json_mode: bool, timeout: float) -> dict:
    payload = {"model": LLM_MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "temperature": 0}
    if not json_mode:
        return _request("/chat/completions", payload, timeout)
    try:
        return _request("/chat/completions", {**payload, "response_format": {"type": "json_object"}}, timeout)
    except urllib.error.HTTPError as e:
        if e.code not in (400, 422):
            raise
        # some servers (e.g. LM Studio) do not know "json_object"; the prompt asks for JSON anyway
        return _request("/chat/completions", payload, timeout)


def _usage(data: dict) -> dict | None:
    """Token counts for Langfuse, or None if the server does not report them."""
    raw = data.get("usage") or {}
    counts = {"input": raw.get("prompt_tokens"), "output": raw.get("completion_tokens")}
    counts = {k: v for k, v in counts.items() if v is not None}
    return {**counts, "unit": "TOKENS"} if counts else None


def generate(prompt: str, json_mode: bool = False, timeout: float | None = None, name: str = "llm") -> str | None:
    """The model's answer, or None if the LLM is switched off, not reachable or reports an error.

    `name` labels the call in Langfuse tracing (see tracing.py), e.g. "korrektur".
    """
    if not ENABLED:
        return None
    metadata = {"llm_url": LLM_URL, "json_mode": json_mode}
    start = tracing.now()
    try:
        data = _chat(prompt, json_mode, timeout or TIMEOUT)
        answer = data["choices"][0]["message"].get("content") or ""
        usage = _usage(data)
    except _ERRORS as e:
        log.warning("LLM-Aufruf '%s' fehlgeschlagen (%s): %s", name, LLM_URL, e)
        tracing.trace_generation(name, LLM_MODEL, prompt, None, start, tracing.now(), error=str(e), metadata=metadata)
        return None
    # reasoning models on some servers put their thoughts into the answer
    answer = re.sub(r"^\s*<think>.*?</think>\s*", "", answer, flags=re.S)
    tracing.trace_generation(name, LLM_MODEL, prompt, answer, start, tracing.now(),
                             usage=usage, metadata=metadata)
    return answer


def status(timeout: float = 3) -> dict:
    """Is the LLM server reachable, and does it offer the configured model? Used for the hint in the form."""
    out = {"aktiv": ENABLED, "url": LLM_URL, "modell": LLM_MODEL, "erreichbar": False, "modell_vorhanden": False,
           "zugriff_verweigert": False}
    if not ENABLED:
        return out
    try:
        names = [m["id"] for m in _request("/models", None, timeout).get("data") or []]
    except urllib.error.HTTPError as e:
        out["zugriff_verweigert"] = out["erreichbar"] = e.code in (401, 403)
        return out
    except _ERRORS:
        return out
    out["erreichbar"] = True
    # Ollama lists "gemma4:latest", while "gemma4" is enough in requests
    out["modell_vorhanden"] = any(n == LLM_MODEL or n.startswith(LLM_MODEL + ":") for n in names)
    out["modelle"] = names
    return out


def warmup() -> None:
    """Load the model into memory in the background, so the first correction is not slow."""
    def run():
        if status().get("modell_vorhanden"):
            generate("OK", timeout=300, name="warmup")

    if ENABLED:
        threading.Thread(target=run, daemon=True).start()
