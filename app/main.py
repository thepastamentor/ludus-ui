"""Ludus UI — FastAPI application entry point."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from .ludus import LudusError
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader
from starlette.templating import Jinja2Templates

from .config import settings
from .helpers import csrf_field, get_flashed, state_badge
from .routes import admin, auth, downloads, ranges, snapshots, sources, templates

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Ludus UI", docs_url=None, redoc_url=None, openapi_url=None)


def _templates():
    t = Jinja2Templates(directory=str(BASE_DIR / "templates"))
    # Provide our own loader so globals are cleanly registered.
    env = t.env
    env.globals["state_badge"] = state_badge
    env.globals["csrf_field"] = csrf_field
    env.globals["get_flashed"] = get_flashed
    return t


app.state.templates = _templates()

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.exception_handler(LudusError)
async def ludus_error_handler(request: Request, exc: LudusError):
    """Clean error page for upstream Ludus API failures (no internal traceback)."""
    if "text/html" in request.headers.get("accept", "*/*") or request.method in (
            "GET", "HEAD"):
        body = (
            "<!doctype html><html><body style='font-family:sans-serif;padding:40px'>"
            f"<h1>Ludus API error ({exc.status})</h1><p>{exc.message}</p>"
            "<p><a href='/' style='color:#06c'>Back to dashboard</a></p></body></html>"
        )
        return HTMLResponse(body, status_code=502)
    return Response(
        content=('{"error": ' + __import__("json").dumps(exc.message) + "}"),
        media_type="application/json", status_code=502,
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = settings.csp
    response.headers["Cache-Control"] = "no-store"
    return response


@app.middleware("http")
async def auth_redirect(request: Request, call_next):
    response = await call_next(request)
    if response.status_code not in (401, 403) or request.method != "GET":
        return response
    # Unauthenticated -> send to login.
    if response.status_code == 401:
        return RedirectResponse("/login", status_code=303)
    # Authenticated but forbidden -> show an explicit 403 page (avoids
    # redirecting a logged-in non-admin back into a confusing login loop).
    return HTMLResponse(
        "<!doctype html><html><body style='font-family:sans-serif;"
        "padding:40px'><h1>403 Forbidden</h1>"
        "<p>You do not have permission to access this page.</p>"
        "<p><a href='/' style='color:#06c'>Back to dashboard</a></p>"
        "</body></html>",
        status_code=403,
    )


app.include_router(auth.router)
app.include_router(ranges.router)
app.include_router(snapshots.router)
app.include_router(templates.router)
app.include_router(admin.router)
app.include_router(downloads.router)
app.include_router(sources.router)