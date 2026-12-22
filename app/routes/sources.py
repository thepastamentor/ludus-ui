"""Sources and Blueprints management: add git sources, import blueprint bundles."""
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..csrf import require_csrf
from ..deps import require_session
from ..helpers import (csrf_field, error_text, flash_error, flash_success,
                       get_flashed, require_identifier)

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/sources", response_class=HTMLResponse)
def sources_page(request: Request, session=Depends(require_session)):
    try:
        sources = ludus.list_sources(session["api_key"]) or []
        for s in sources:
            try:
                s["catalog"] = ludus.get_source_catalog(session["api_key"], s["sourceID"]) or {}
            except ludus.LudusError:
                s["catalog"] = {}
    except ludus.LudusError as e:
        return render(request, "sources.html", session=session, sources=[],
                      error=error_text(e))
    return render(request, "sources.html", session=session, sources=sources)


@router.post("/sources/add")
def sources_add(request: Request, session=Depends(require_session),
                url: str = Form(...), ref: str = Form(""), source_id: str = Form(""),
                csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    try:
        ludus.create_source(session["api_key"], url.strip(), ref=ref.strip() or None,
                            source_id=source_id.strip() or None)
        flash_success(session, "Source added.")
    except ludus.LudusError as e:
        flash_error(session, f"Add source failed: {error_text(e)}")
    return RedirectResponse("/sources", status_code=303)


@router.post("/sources/{source_id}/sync")
def sources_sync(request: Request, source_id: str, session=Depends(require_session),
                 csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    try:
        ludus.sync_source(session["api_key"], source_id)
        flash_success(session, "Source synced.")
    except ludus.LudusError as e:
        flash_error(session, f"Sync failed: {error_text(e)}")
    return RedirectResponse("/sources", status_code=303)


@router.post("/sources/{source_id}/delete")
def sources_delete(request: Request, source_id: str, session=Depends(require_session),
                   csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    try:
        ludus.delete_source(session["api_key"], source_id)
        flash_success(session, "Source deleted.")
    except ludus.LudusError as e:
        flash_error(session, f"Delete source failed: {error_text(e)}")
    return RedirectResponse("/sources", status_code=303)


@router.get("/blueprints", response_class=HTMLResponse)
def blueprints_page(request: Request, session=Depends(require_session)):
    try:
        blueprints = ludus.list_blueprints(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "blueprints.html", session=session, blueprints=[],
                      error=error_text(e))
    return render(request, "blueprints.html", session=session, blueprints=blueprints)


@router.post("/blueprints/import")
async def blueprints_import(request: Request, session=Depends(require_session),
                            archive: UploadFile = File(...),
                            csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    data = await archive.read()
    if not data:
        flash_error(session, "Import failed: empty file.")
        return RedirectResponse("/blueprints", status_code=303)
    try:
        ludus.import_blueprint(session["api_key"], data, archive.filename or "blueprint.tar.gz")
        flash_success(session, "Blueprint imported.")
    except ludus.LudusError as e:
        flash_error(session, f"Import failed: {error_text(e)}")
    return RedirectResponse("/blueprints", status_code=303)