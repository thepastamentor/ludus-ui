"""Login / logout / dashboard."""
import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..config import settings
from ..csrf import require_csrf
from ..deps import get_session
from ..helpers import add_flash, flash_error, flash_success, new_login_csrf
from ..sessions import store

router = APIRouter()

LOGIN_CSRF_COOKIE = "ludusui_login_csrf"


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


def _login_response(request, error=None, csrf=None):
    """Render the login page and keep the login-CSRF cookie in sync with the form."""
    csrf = csrf or new_login_csrf()
    response = render(request, "login.html", error=error, csrf=csrf)
    response.set_cookie(LOGIN_CSRF_COOKIE, csrf, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")
    return response


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, session=Depends(get_session)):
    if session:
        return RedirectResponse("/", status_code=303)
    return _login_response(request)


@router.post("/login")
def login(request: Request, api_key: str = Form(...),
          csrf_token: str = Form("")):
    # Double-submit: the form token must match the login CSRF cookie.
    if not csrf_token or csrf_token != request.cookies.get(LOGIN_CSRF_COOKIE, ""):
        return _login_response(request, error="Invalid CSRF token. Please refresh and try again.")
    try:
        whoami = ludus.whoami(api_key.strip())
    except ludus.LudusError as e:
        detail = e.detail if isinstance(e.detail, str) else e.message
        return _login_response(request, error=f"Authentication failed: {detail}")
    sid = store.create(api_key.strip(), whoami)
    resp = RedirectResponse("/", status_code=303)
    resp.set_cookie(settings.cookie_name, sid, httponly=True, samesite="strict",
                    secure=request.url.scheme == "https",
                    max_age=settings.session_ttl_seconds)
    resp.delete_cookie(LOGIN_CSRF_COOKIE)
    return resp


@router.post("/logout")
def logout(request: Request, session=Depends(get_session),
           csrf_token: str = Form("")):
    if session:
        require_csrf(session, csrf_token)
        store.delete(request.cookies.get(settings.cookie_name))
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(settings.cookie_name)
    return resp


@router.get("/", response_class=HTMLResponse)
def home(request: Request, session=Depends(get_session)):
    if not session:
        return RedirectResponse("/login", status_code=303)
    viewing = session.get("impersonating")
    whoami = session["whoami"]
    user = whoami.get("user", {})
    try:
        if viewing:
            whoami = ludus.whoami(session["api_key"], user_id=viewing)
            user = whoami.get("user", {})
            ranges = ludus.list_all_ranges(session["api_key"], user_id=viewing)
        else:
            ranges = ludus.list_ranges_accessible(session["api_key"])
    except ludus.LudusError:
        ranges = []
    return render(request, "dashboard.html", session=session, user=user, ranges=ranges,
                  viewing=viewing)