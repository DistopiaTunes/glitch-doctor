"""API do Glitch Doctor. Uso local: `python -m uv run uvicorn glitch_api.main:app --reload`."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from glitch_api.config import get_settings
from glitch_api.db import init_db
from glitch_api.models import PROCESS_CATEGORIES
from glitch_api.routes import images, jobs
from glitch_core import ANALYSIS_VERSION, __version__
from glitch_core.generator import GENERATOR_VERSION
from glitch_core.generator.schemas import OPERATION_TYPES, GeneratorParams
from glitch_core.metrics import CATALOG


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Glitch Doctor", version=__version__, lifespan=lifespan)
app.include_router(images.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "job_mode": get_settings().effective_job_mode}


@app.get("/api/meta")
def meta():
    """Tudo que o frontend precisa para se configurar: versões, métricas e esquema do gerador."""
    return {
        "version": __version__,
        "analysis_version": ANALYSIS_VERSION,
        "generator_version": GENERATOR_VERSION,
        "process_categories": PROCESS_CATEGORIES,
        "metrics": [m.model_dump() for m in CATALOG],
        "generator_schema": GeneratorParams.model_json_schema(),
        "operation_defaults": {t.model_fields["op"].default: t().model_dump() for t in OPERATION_TYPES},
    }


# Frontend compilado (frontend/dist), quando existir: SPA com fallback para index.html.
_dist = get_settings().frontend_dist
if (_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str, request: Request):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        f = (_dist / path).resolve()
        if path and f.is_file() and _dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(_dist / "index.html")
