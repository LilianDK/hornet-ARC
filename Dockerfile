# Docker Hardened Images (kostenlos, brauchen aber einmalig eine Anmeldung): docker login dhi.io
FROM dhi.io/uv:0-debian13 AS uv

# Build-Stufe: hat eine Shell und läuft als root, landet nicht im fertigen Image
FROM dhi.io/python:3.12-debian13-dev AS build

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    UV_PYTHON_DOWNLOADS=never

COPY --from=uv /usr/local/bin/uv /usr/local/bin/uv

WORKDIR /srv
COPY requirements.txt .
RUN uv venv --python python3.12 .venv && uv pip install -r requirements.txt
RUN mkdir -p /dirs/data

# Laufzeit-Stufe: keine Shell, kein Paketmanager, kein root
FROM dhi.io/python:3.12-debian13

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HORNET_DB=/data/referenzen.db \
    PATH=/srv/.venv/bin:$PATH

WORKDIR /srv
COPY --from=build /srv/.venv ./.venv
COPY LICENSE .
COPY app ./app
COPY --from=build --chown=10001:10001 /dirs/data /data

# Bewusst 10001 statt des Standardbenutzers 65532: Dateien in vorhandenen Volumes gehören 10001
# und bleiben so beschreibbar. Das Helm-Chart verwendet dieselbe Nummer.
USER 10001:10001
VOLUME /data
EXPOSE 38471

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:38471/api/health', timeout=4)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "38471"]
