"""${{ values.name }}: ${{ values.description }}

Gerado pelo golden path python-service da Internal Developer Platform.
"""

import os

from fastapi import FastAPI

SERVICE = "${{ values.name }}"
VERSION = os.getenv("APP_VERSION", "0.1.0")

app = FastAPI(title=SERVICE, version=VERSION, docs_url=None, redoc_url=None)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict:
    return {"status": "ready"}


@app.get("/")
def root() -> dict:
    return {"service": SERVICE, "version": VERSION, "tier": "${{ values.tier }}"}
