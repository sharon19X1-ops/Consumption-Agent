"""FastAPI backend for the Consumption Agent dashboard.

Exposes the same data the CLI report uses as JSON, and (when built) serves
the React single-page app from ``frontend/dist``.

Run locally:
    uvicorn consumption_agent.api:app --reload
or via the CLI:
    consumption-agent serve
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from consumption_agent import __version__
from consumption_agent import service
from consumption_agent.report import build_csv

_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI(
    title="Consumption Agent API",
    version=__version__,
    description="Track AI tool token consumption and cost.",
)

# In dev the Vite server (port 5173) talks to this API on another port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def safe_static_path(base: Path, path: str) -> Path | None:
    """Resolve ``path`` under ``base``, or None if it escapes (path traversal)."""
    base = base.resolve()
    candidate = (base / path).resolve()
    if candidate.is_file() and candidate.is_relative_to(base):
        return candidate
    return None


def _parse(value: str | None, fallback: date) -> date:
    if not value:
        return fallback
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid date: {value!r} (use YYYY-MM-DD)")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/providers")
def providers() -> dict:
    return {"providers": service.provider_status()}


@app.get("/api/report")
def report(
    start: str | None = Query(None, description="YYYY-MM-DD"),
    end: str | None = Query(None, description="YYYY-MM-DD"),
) -> dict:
    """Run every configured provider for the window and return a JSON snapshot."""
    default_start, default_end = service.default_window()
    start_d = service.clamp_epoch(_parse(start, default_start))
    end_d = _parse(end, default_end)
    if end_d < start_d:
        raise HTTPException(status_code=422, detail="end must be on or after start")
    return service.run_report(start_d, end_d)


@app.get("/api/report.csv")
def report_csv(
    start: str | None = Query(None, description="YYYY-MM-DD"),
    end: str | None = Query(None, description="YYYY-MM-DD"),
) -> Response:
    """The per-tool detail as a downloadable CSV (same data as /api/report)."""
    default_start, default_end = service.default_window()
    start_d = service.clamp_epoch(_parse(start, default_start))
    end_d = _parse(end, default_end)
    if end_d < start_d:
        raise HTTPException(status_code=422, detail="end must be on or after start")
    data = service.run_report(start_d, end_d)
    filename = f"consumption_{start_d}_{end_d}.csv"
    return Response(
        content=build_csv(data),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------- #
# Serve the built frontend (if present). API routes above take precedence.
# --------------------------------------------------------------------------- #
if _FRONTEND_DIST.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=_FRONTEND_DIST / "assets"),
        name="assets",
    )

    @app.get("/")
    def _index() -> FileResponse:
        return FileResponse(_FRONTEND_DIST / "index.html")

    @app.get("/api/{path:path}")
    def _api_not_found(path: str):
        # Unknown API paths must 404, not fall through to the SPA fallback
        # below (which would return index.html with a 200).
        raise HTTPException(status_code=404, detail="Not found")

    @app.get("/{path:path}")
    def _spa(path: str) -> FileResponse:
        # Serve real files, but never escape the dist directory (path traversal).
        candidate = safe_static_path(_FRONTEND_DIST, path)
        if candidate is not None:
            return FileResponse(candidate)
        # Fall back to index.html for client-side routes.
        return FileResponse(_FRONTEND_DIST.resolve() / "index.html")
