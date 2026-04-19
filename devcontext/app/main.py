from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from devcontext.api.routes import router
from devcontext.app.config import get_settings

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="DevContext Engine", version="0.1.0")
app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
def health():
    settings = get_settings()
    return {"status": "ok", "db_path": str(settings.db_path)}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
