"""Template helpers and small utilities."""
import re
import secrets

from fastapi import HTTPException, Request


def state_badge(state):
    state = (state or "").upper()
    cls = "muted"
    if state in ("DEPLOYED", "RUNNING", "READY", "SUCCESS"):
        cls = "green"
    elif state in ("DEPLOYING", "BUILDING", "STARTING", "POWERED ON"):
        cls = "amber"
    elif state in ("ERROR", "FAILURE", "FAILED", "ABORTED", "POWERED OFF", "DESTROYED"):
        cls = "red"
    return f'<span class="badge {cls}">{state}</span>'


def csrf_field(session):
    token = session["csrf"]
    return f'<input type="hidden" name="csrf_token" value="{token}">'


def add_flash(session, kind, text):
    session.setdefault("flashes", []).append([kind, text])


def get_flashed(request: Request, session):
    msgs = session.get("flashes", [])
    session["flashes"] = []
    return msgs


def flash_error(session, message):
    add_flash(session, "error", message)


def flash_success(session, message):
    add_flash(session, "success", message)


def new_login_csrf():
    return secrets.token_urlsafe(32)


def error_text(e):
    """Return the most useful message from a LudusError (prefers the API detail)."""
    detail = getattr(e, "detail", None)
    if isinstance(detail, dict):
        for key in ("error", "message", "result"):
            if isinstance(detail.get(key), str) and detail[key]:
                return detail[key]
    if isinstance(detail, str) and detail:
        return detail
    return getattr(e, "message", str(e))


_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def require_identifier(value, field="identifier"):
    """Validate an identifier (rangeID/userID/group/snapshot name) server-side."""
    if not isinstance(value, str) or not _IDENTIFIER_RE.match(value):
        raise HTTPException(status_code=400, detail=f"Invalid {field}")