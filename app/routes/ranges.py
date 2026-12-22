"""Ranges: list, create, delete, VM power, config, deploy, abort, logs."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..csrf import require_csrf
from ..deps import (current_user, impersonating_user, require_admin,
                    require_session)
from ..helpers import (csrf_field, error_text, flash_error, flash_success,
                       get_flashed, require_identifier, state_badge)

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/ranges", response_class=HTMLResponse)
def ranges_list(request: Request, session=Depends(require_session)):
    user = current_user(session)
    viewing = impersonating_user(session)
    try:
        if viewing:
            ranges = ludus.list_all_ranges(session["api_key"], user_id=viewing)
        elif user.get("isAdmin"):
            ranges = ludus.list_all_ranges(session["api_key"])
        else:
            ranges = ludus.list_ranges_accessible(session["api_key"])
        blueprints = ludus.list_blueprints(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "ranges.html", session=session, ranges=[],
                      blueprints=[], error=str(e))
    return render(request, "ranges.html", session=session, ranges=ranges or [],
                  blueprints=blueprints, is_admin=user.get("isAdmin", False),
                  viewing=viewing)


@router.post("/ranges/create")
def ranges_create(request: Request, session=Depends(require_admin),
                  name: str = Form(...), range_id: str = Form(...),
                  description: str = Form(""), purpose: str = Form(""),
                  blueprint_id: str = Form(""), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(range_id, "range ID")
    blueprint_id = blueprint_id or None
    if blueprint_id:
        # Ensure the blueprint's Ansible roles/collections are installed for the
        # logged-in user BEFORE creating, so the range isn't left half-created
        # when the blueprint apply fails on missing dependencies.
        try:
            ludus.install_blueprint_deps(session["api_key"], blueprint_id)
        except ludus.LudusError as e:
            flash_error(session, f"Installing blueprint dependencies failed: {error_text(e)}")
            return RedirectResponse("/ranges", status_code=303)
    try:
        ludus.create_range(session["api_key"], name, range_id.upper(), description, purpose,
                           blueprint_id=blueprint_id)
        flash_success(session, f"Range {range_id.upper()} created.")
    except ludus.LudusError as e:
        flash_error(session, f"Create failed: {error_text(e)}")
    return RedirectResponse("/ranges", status_code=303)


@router.post("/ranges/delete/{range_id}")
def ranges_delete(request: Request, range_id: str, session=Depends(require_admin),
                  csrf_token: str = Form(""), force: str = Form("false")):
    require_csrf(session, csrf_token)
    try:
        ludus.delete_range(session["api_key"], range_id=range_id, force=(force == "true"))
        flash_success(session, f"Range {range_id} deleted.")
    except ludus.LudusError as e:
        flash_error(session, f"Delete failed: {error_text(e)}")
    return RedirectResponse("/ranges", status_code=303)


@router.get("/ranges/{range_id}", response_class=HTMLResponse)
def range_detail(request: Request, range_id: str, session=Depends(require_session)):
    viewing = impersonating_user(session)
    user = current_user(session)
    try:
        data = ludus.get_range(session["api_key"], range_id, user_id=viewing)
    except ludus.LudusError as e:
        return render(request, "range_detail.html", session=session,
                      range_id=range_id, error=str(e))
    # The Ludus API names this field "VMs" with camelCase fields; tolerate both.
    rng = data
    vms = (data or {}).get("VMs") or (data or {}).get("vms") or []
    # Admin-only: users for the assign dropdown + current access on this range.
    users = []
    access = []
    if user.get("isAdmin") and not viewing:
        try:
            users = ludus.list_users(session["api_key"]) or []
            access = ludus.list_range_users(session["api_key"], range_id) or []
        except ludus.LudusError:
            pass
    return render(request, "range_detail.html", session=session, rng=rng,
                  range_id=range_id, vms=vms or [], users=users, access=access,
                  is_admin=user.get("isAdmin", False))
