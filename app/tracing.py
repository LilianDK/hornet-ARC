"""Optional tracing of the LLM calls to a self-hosted Langfuse instance.

Tracing is on only if all three variables are set:
    LANGFUSE_HOST         URL of the self-hosted Langfuse, e.g. http://langfuse.intern:3000
    LANGFUSE_PUBLIC_KEY   project public key (pk-lf-...)
    LANGFUSE_SECRET_KEY   project secret key (sk-lf-...)

Langfuse Cloud (*.langfuse.com) is refused, because hornet-ARC must not send data to a public cloud.
Set LANGFUSE_ALLOW_CLOUD=1 only if that is ever explicitly approved.

Events go to the Langfuse ingestion API (/api/public/ingestion) in a background thread.
Errors are logged and never affect the app.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import threading
import urllib.request
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

log = logging.getLogger("hornet.tracing")

HOST = os.environ.get("LANGFUSE_HOST", "").rstrip("/")
PUBLIC_KEY = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
SECRET_KEY = os.environ.get("LANGFUSE_SECRET_KEY", "")
RELEASE = os.environ.get("LANGFUSE_RELEASE", "")


def _is_cloud(host: str) -> bool:
    h = (urlparse(host).hostname or "").lower()
    return h == "langfuse.com" or h.endswith(".langfuse.com")


def _enabled() -> bool:
    if not (HOST and PUBLIC_KEY and SECRET_KEY):
        return False
    if _is_cloud(HOST) and os.environ.get("LANGFUSE_ALLOW_CLOUD") != "1":
        return False
    return True


ENABLED = _enabled()
if HOST and not ENABLED and _is_cloud(HOST):
    log.warning("LANGFUSE_HOST zeigt auf Langfuse Cloud. Tracing bleibt aus (keine Public Cloud).")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _send(batch: list[dict]) -> None:
    auth = base64.b64encode(f"{PUBLIC_KEY}:{SECRET_KEY}".encode()).decode()
    req = urllib.request.Request(f"{HOST}/api/public/ingestion", data=json.dumps({"batch": batch}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read() or b"{}")
            if body.get("errors"):
                log.warning("Langfuse hat Ereignisse abgelehnt: %s", body["errors"])
    except Exception as e:  # never break the app because of tracing
        log.warning("Langfuse-Tracing fehlgeschlagen: %s", e)


def trace_generation(name: str, model: str, prompt: str, output: str | None, start: str, end: str,
                     usage: dict | None = None, error: str | None = None, metadata: dict | None = None) -> None:
    """Send one trace with one generation (an LLM call) to Langfuse, in the background."""
    if not ENABLED:
        return
    trace_id = str(uuid.uuid4())
    trace = {"id": trace_id, "name": name, "timestamp": start, "input": prompt, "output": output,
             "metadata": metadata or {}, "tags": ["hornet-ARC"]}
    if RELEASE:
        trace["release"] = RELEASE
    gen = {"id": str(uuid.uuid4()), "traceId": trace_id, "name": name, "model": model, "startTime": start,
           "endTime": end, "input": prompt, "output": output, "metadata": metadata or {}}
    if usage:
        gen["usage"] = usage
    if error:
        gen["level"] = "ERROR"
        gen["statusMessage"] = error
    batch = [{"id": str(uuid.uuid4()), "timestamp": start, "type": "trace-create", "body": trace},
             {"id": str(uuid.uuid4()), "timestamp": end, "type": "generation-create", "body": gen}]
    threading.Thread(target=_send, args=(batch,), daemon=True).start()


now = _now
