"""Admin-only: users and groups. All routes enforce admin server-side."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..csrf import require_csrf
from ..deps import require_admin
from ..helpers import (csrf_field, error_text, flash_error, flash_success,
                       get_flashed, require_identifier)

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


def _admin(request):
    return require_admin


# ---------------- Users ----------------

@router.get("/admin/users", response_class=HTMLResponse)
def admin_users(request: Request, session=Depends(require_admin)):
    try:
        users = ludus.list_users(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "admin_users.html", session=session, users=[], error=str(e))
    return render(request, "admin_users.html", session=session, users=users)


@router.post("/admin/users/create")
def admin_user_create(request: Request, session=Depends(require_admin),
                      name: str = Form(...), user_id: str = Form(...),
                      email: str = Form(""), is_admin: str = Form("false"),
                      csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    created = None
    try:
        created = ludus.create_user(session["api_key"], name, user_id.upper(),
                                    is_admin == "true", email)
        flash_success(session,
                      f"User {user_id.upper()} created. API key: {created.get('apiKey', '')}")
    except ludus.LudusError as e:
        flash_error(session, f"Create user failed: {error_text(e)}")
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/admin/users/delete")
def admin_user_delete(request: Request, session=Depends(require_admin),
                      user_id: str = Form(...), delete_range: str = Form("false"),
                      csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    try:
        ludus.delete_user(session["api_key"], user_id, delete_default_range=(delete_range == "true"))
        flash_success(session, f"User {user_id} deleted.")
    except ludus.LudusError as e:
        flash_error(session, f"Delete user failed: {error_text(e)}")
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/admin/users/impersonate")
def admin_user_impersonate(request: Request, session=Depends(require_admin),
                           user_id: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    who = session["whoami"].get("user", {})
    if user_id == who.get("userID"):
        session.pop("impersonating", None)
        flash_success(session, "Viewing your own profile.")
        return RedirectResponse("/ranges", status_code=303)
    session["impersonating"] = user_id
    flash_success(session, f"Now viewing ranges as {user_id}.")
    return RedirectResponse("/ranges", status_code=303)


@router.post("/admin/users/stop-impersonate")
def admin_user_stop_impersonate(request: Request, session=Depends(require_admin),
                                csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    session.pop("impersonating", None)
    flash_success(session, "Stopped impersonating.")
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/admin/users/reset-key")
def admin_user_reset_key(request: Request, session=Depends(require_admin),
                         user_id: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(user_id, "user ID")
    try:
        result = ludus.reset_api_key(session["api_key"], user_id=user_id)
        key = result.get("result", {}).get("apiKey", "")
        flash_success(session, f"New API key for {user_id}: {key}")
    except ludus.LudusError as e:
        flash_error(session, f"Reset key failed: {error_text(e)}")
    return RedirectResponse("/admin/users", status_code=303)


# ---------------- Groups ----------------

@router.get("/admin/groups", response_class=HTMLResponse)
def admin_groups(request: Request, session=Depends(require_admin)):
    try:
        groups = ludus.list_groups(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "admin_groups.html", session=session, groups=[], error=str(e))
    return render(request, "admin_groups.html", session=session, groups=groups)


@router.post("/admin/groups/create")
def admin_group_create(request: Request, session=Depends(require_admin),
                       name: str = Form(...), description: str = Form(""),
                       csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    require_identifier(name, "group name")
    try:
        ludus.create_group(session["api_key"], name, description)
        flash_success(session, f"Group {name} created.")
    except ludus.LudusError as e:
        flash_error(session, f"Create group failed: {error_text(e)}")
    return RedirectResponse("/admin/groups", status_code=303)


@router.post("/admin/groups/delete")
def admin_group_delete(request: Request, session=Depends(require_admin),
                       name: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    try:
        ludus.delete_group(session["api_key"], name)
        flash_success(session, f"Group {name} deleted.")
    except ludus.LudusError as e:
        flash_error(session, f"Delete group failed: {error_text(e)}")
    return RedirectResponse("/admin/groups", status_code=303)


@router.get("/admin/groups/{name}/manage", response_class=HTMLResponse)
def admin_group_manage(request: Request, name: str, session=Depends(require_admin)):
    try:
        members = ludus.list_group_members(session["api_key"], name) or []
        granges = ludus.list_group_ranges(session["api_key"], name) or []
        users = ludus.list_users(session["api_key"]) or []
        ranges = ludus.list_all_ranges(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "admin_group_manage.html", session=session, name=name,
                      error=str(e), members=[], granges=[], users=[], ranges=[])
    return render(request, "admin_group_manage.html", session=session, name=name,
                  members=members, granges=granges, users=users, ranges=ranges)


@router.post("/admin/groups/{name}/members/add")
def admin_group_members_add(request: Request, name: str, session=Depends(require_admin),
                            user_ids: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    ids = [u.strip() for u in user_ids.split(",") if u.strip()]
    try:
        ludus.add_group_users(session["api_key"], name, ids)
        flash_success(session, f"Added {len(ids)} user(s) to {name}.")
    except ludus.LudusError as e:
        flash_error(session, f"Add members failed: {error_text(e)}")
    return RedirectResponse(f"/admin/groups/{name}/manage", status_code=303)


@router.post("/admin/groups/{name}/members/remove")
def admin_group_members_remove(request: Request, name: str, session=Depends(require_admin),
                               user_ids: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    ids = [u.strip() for u in user_ids.split(",") if u.strip()]
    try:
        ludus.remove_group_users(session["api_key"], name, ids)
        flash_success(session, f"Removed {len(ids)} user(s) from {name}.")
    except ludus.LudusError as e:
        flash_error(session, f"Remove members failed: {error_text(e)}")
    return RedirectResponse(f"/admin/groups/{name}/manage", status_code=303)


@router.post("/admin/groups/{name}/ranges/add")
def admin_group_ranges_add(request: Request, name: str, session=Depends(require_admin),
                           range_ids: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    ids = [r.strip() for r in range_ids.split(",") if r.strip()]
    try:
        ludus.add_group_ranges(session["api_key"], name, ids)
        flash_success(session, f"Added {len(ids)} range(s) to {name}.")
    except ludus.LudusError as e:
        flash_error(session, f"Add ranges failed: {error_text(e)}")
    return RedirectResponse(f"/admin/groups/{name}/manage", status_code=303)


@router.post("/admin/groups/{name}/ranges/remove")
def admin_group_ranges_remove(request: Request, name: str, session=Depends(require_admin),
                              range_ids: str = Form(...), csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    ids = [r.strip() for r in range_ids.split(",") if r.strip()]
    try:
        ludus.remove_group_ranges(session["api_key"], name, ids)
        flash_success(session, f"Removed {len(ids)} range(s) from {name}.")
    except ludus.LudusError as e:
        flash_error(session, f"Remove ranges failed: {error_text(e)}")
    return RedirectResponse(f"/admin/groups/{name}/manage", status_code=303)