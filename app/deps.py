"""Shared FastAPI dependencies: session, current user, admin gating."""
from fastapi import Cookie, Depends, HTTPException, Request

from .config import settings
from .sessions import store

SESSION_COOKIE = settings.cookie_name


def get_session(sid: str | None = Cookie(default=None, alias=SESSION_COOKIE)):
    return store.get(sid)


def require_session(session=Depends(get_session)):
    if session is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    return session


def require_admin(session=Depends(require_session)):
    whoami = session["whoami"]
    user = (whoami or {}).get("user", {})
    if not user.get("isAdmin"):
        raise HTTPException(status_code=403, detail="Admin access required")
    return session


def current_user(session=Depends(require_session)):
    whoami = session.get("whoami") or {}
    return whoami.get("user", {})


def impersonating_user(session=Depends(require_session)):
    """The userID an admin is viewing-as, or None. Only admins can impersonate."""
    return session.get("impersonating") or None


def api_key_of(session):
    return session["api_key"]