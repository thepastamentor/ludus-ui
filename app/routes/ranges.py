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


@router.post("/ranges/{range_id}/assign")
def range_assign(request: Request, range_id: str, session=Depends(require_admin),
                 user_id: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    try:
        ludus.assign_range(session["api_key"], user_id, range_id)
        flash_success(session, f"Range {range_id} assigned to {user_id}.")
    except ludus.LudusError as e:
        flash_error(session, f"Assign failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}", status_code=303)


@router.post("/ranges/{range_id}/revoke")
def range_revoke(request: Request, range_id: str, session=Depends(require_admin),
                 user_id: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    try:
        ludus.revoke_range(session["api_key"], user_id, range_id)
        flash_success(session, f"Revoked {user_id}'s access to {range_id}.")
    except ludus.LudusError as e:
        flash_error(session, f"Revoke failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}", status_code=303)


@router.post("/ranges/{range_id}/make-blueprint")
def range_make_blueprint(request: Request, range_id: str, session=Depends(require_admin),
                         blueprint_id: str = Form(...), name: str = Form(""),
                         csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(blueprint_id, "blueprint ID")
    try:
        ludus.create_blueprint_from_range(session["api_key"], blueprint_id,
                                          name or f"Blueprint for {range_id}", range_id)
        flash_success(session, f"Blueprint {blueprint_id} created from range {range_id}.")
    except ludus.LudusError as e:
        flash_error(session, f"Create blueprint failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}", status_code=303)


@router.post("/ranges/{range_id}/power")
def range_power(request: Request, range_id: str, session=Depends(require_session),
                action: str = Form(...), machines: str = Form(...),
                csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    machine_list = [m.strip() for m in machines.split(",") if m.strip()] or ["all"]
    try:
        if action == "on":
            ludus.power_on(session["api_key"], machine_list, range_id, user_id=viewing)
            flash_success(session, f"Power on requested for {range_id}.")
        else:
            ludus.power_off(session["api_key"], machine_list, range_id, user_id=viewing)
            flash_success(session, f"Power off requested for {range_id}.")
    except ludus.LudusError as e:
        flash_error(session, f"Power action failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}", status_code=303)


@router.get("/ranges/{range_id}/config", response_class=HTMLResponse)
def range_config_view(request: Request, range_id: str, session=Depends(require_session)):
    viewing = impersonating_user(session)
    try:
        cfg = ludus.get_range_config(session["api_key"], range_id, user_id=viewing)
    except ludus.LudusError as e:
        return render(request, "range_config.html", session=session,
                      range_id=range_id, config="", error=str(e))
    text = cfg.get("result", "") if isinstance(cfg, dict) else str(cfg)
    return render(request, "range_config.html", session=session, range_id=range_id,
                  config=text)


@router.post("/ranges/{range_id}/config")
def range_config_save(request: Request, range_id: str, session=Depends(require_session),
                      config_yaml: str = Form(...), action: str = Form("save"),
                      csrf_token: str = Form(""), force: str = Form("false")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    if action == "deploy":
        try:
            ludus.deploy_range(session["api_key"], range_id, user_id=viewing)
            flash_success(session, "Deployment started.")
        except ludus.LudusError as e:
            flash_error(session, f"Deploy failed: {error_text(e)}")
        return RedirectResponse(f"/ranges/{range_id}/config", status_code=303)
    try:
        ludus.update_range_config(session["api_key"], config_yaml, range_id,
                                  force=(force == "true"), user_id=viewing)
        flash_success(session, "Configuration saved.")
    except ludus.LudusError as e:
        flash_error(session, f"Save failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}/config", status_code=303)


@router.post("/ranges/{range_id}/abort")
def range_abort(request: Request, range_id: str, session=Depends(require_session),
                csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    viewing = impersonating_user(session)
    try:
        ludus.abort_deploy(session["api_key"], range_id, user_id=viewing)
        flash_success(session, "Deployment aborted.")
    except ludus.LudusError as e:
        flash_error(session, f"Abort failed: {error_text(e)}")
    return RedirectResponse(f"/ranges/{range_id}/config", status_code=303)


@router.get("/ranges/{range_id}/logs/partial", response_class=HTMLResponse)
def range_logs_partial(request: Request, range_id: str, cursor: int = 0,
                       session=Depends(require_session)):
    viewing = impersonating_user(session)
    try:
        data = ludus.get_range_logs(session["api_key"], range_id, cursor=cursor,
                                    user_id=viewing)
    except ludus.LudusError:
        # No range logs yet (e.g. the range has never been deployed): show a
        # benign empty state and keep polling so a new deploy shows up.
        return render(request, "_logs.html", logs="No deployment logs yet.", cursor=cursor, range_id=range_id)
    text = data.get("result", "") if isinstance(data, dict) else str(data)
    new_cursor = data.get("cursor", cursor) if isinstance(data, dict) else cursor
    return render(request, "_logs.html", logs=text, cursor=new_cursor, range_id=range_id)