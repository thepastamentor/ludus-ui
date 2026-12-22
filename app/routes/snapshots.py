"""Snapshots and testing mode."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..csrf import require_csrf
from ..deps import impersonating_user, require_session
from ..helpers import (csrf_field, error_text, flash_error, flash_success,
                       get_flashed, require_identifier)

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/snapshots", response_class=HTMLResponse)
def snapshots_page(request: Request, range: str = "", session=Depends(require_session)):
    snapshots = []
    rng = range or ""
    viewing = impersonating_user(session)
    try:
        if rng:
            data = ludus.list_snapshots(session["api_key"], rng, user_id=viewing) or {}
            snapshots = data.get("snapshots", []) if isinstance(data, dict) else []
    except ludus.LudusError as e:
        return render(request, "snapshots.html", session=session, range=rng,
                      snapshots=[], error=str(e))
    return render(request, "snapshots.html", session=session, range=rng,
                  snapshots=snapshots)


@router.post("/snapshots/create")
def snapshot_create(request: Request, session=Depends(require_session),
                    range: str = Form(""), name: str = Form(""),
                    description: str = Form(""), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(name, "snapshot name")
    viewing = impersonating_user(session)
    try:
        ludus.create_snapshot(session["api_key"], range or None, name=name,
                              description=description, vmids=[], include_ram=True,
                              user_id=viewing)
        flash_success(session, "Snapshot created.")
    except ludus.LudusError as e:
        flash_error(session, f"Snapshot failed: {error_text(e)}")
    return RedirectResponse(f"/snapshots?range={range}", status_code=303)


@router.post("/snapshots/{snap}/rollback")
def snapshot_rollback(request: Request, snap: str, session=Depends(require_session),
                      range: str = Form(""), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    try:
        ludus.rollback_snapshot(session["api_key"], range or None, name=snap, vmids=[],
                                user_id=viewing)
        flash_success(session, f"Rollback to {snap} started.")
    except ludus.LudusError as e:
        flash_error(session, f"Rollback failed: {error_text(e)}")
    return RedirectResponse(f"/snapshots?range={range}", status_code=303)


@router.post("/snapshots/{snap}/delete")
def snapshot_delete(request: Request, snap: str, session=Depends(require_session),
                    range: str = Form(""), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    try:
        ludus.remove_snapshot(session["api_key"], range or None, name=snap, vmids=[],
                              user_id=viewing)
        flash_success(session, f"Snapshot {snap} deleted.")
    except ludus.LudusError as e:
        flash_error(session, f"Delete failed: {error_text(e)}")
    return RedirectResponse(f"/snapshots?range={range}", status_code=303)


@router.post("/ranges/{range_id}/testing")
def testing_toggle(request: Request, range_id: str, session=Depends(require_session),
                   action: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    try:
        if action == "start":
            ludus.testing_start(session["api_key"], range_id, user_id=viewing)
            flash_success(session, "Testing mode started (snapshot + block outbound).")
        else:
            ludus.testing_stop(session["api_key"], range_id, user_id=viewing)
            flash_success(session, "Testing mode stopped (revert snapshots).")
    except ludus.LudusError as e:
        flash_error(session, f"Testing toggle failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}", status_code=303)