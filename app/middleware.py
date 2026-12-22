"""Middleware: Betrieb unter einem Unterpfad und Cache-Regel der Oberfläche."""
from __future__ import annotations

from fastapi import Request


def normalize_prefix(value: str) -> str:
    """"hornet/" -> "/hornet"; leer oder "/" -> "" (kein Unterpfad)."""
    path = value.strip("/")
    return f"/{path}" if path else ""


async def no_stale_static(request: Request, call_next):
    """Oberfläche (HTML/CSS/JS) immer neu prüfen lassen, damit Änderungen nach einem Neuladen sofort sichtbar sind."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class RootPathMiddleware:
    """Entfernt das Präfix vom Anfangspfad, damit der Dienst unter /hornet/... wie unter /... antwortet.

    Anfragen ohne das Präfix laufen unverändert durch, der Proxy darf es also auch selbst abschneiden.
    """

    def __init__(self, app, prefix: str):
        self.app, self.prefix = app, prefix

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and self.prefix:
            path = scope["path"]
            if path == self.prefix:  # /hornet -> /hornet/, sonst stimmen die relativen Links nicht
                await self._redirect(scope, send)
                return
            if path.startswith(self.prefix + "/"):
                scope = dict(scope, path=path[len(self.prefix):])
                if scope.get("raw_path"):
                    scope["raw_path"] = scope["raw_path"][len(self.prefix):]
        await self.app(scope, receive, send)

    async def _redirect(self, scope, send):
        query = scope.get("query_string", b"").decode()
        target = self.prefix + "/" + ("?" + query if query else "")
        await send({"type": "http.response.start", "status": 307,
                    "headers": [(b"location", target.encode()), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})
