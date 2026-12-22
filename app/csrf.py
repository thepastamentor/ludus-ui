"""Synchronizer-token CSRF protection.

Every state-changing request (POST/PUT/PATCH/DELETE) must carry the CSRF token
that lives in the server-side session. Forms embed it as a hidden field; HTMX
requests send it as the `X-CSRF-Token` header.
"""
import hmac

from fastapi import HTTPException


def token_for(session):
    return session["csrf"]


def render_field(session):
    token = token_for(session)
    return (
        f'<input type="hidden" name="csrf_token" value="{token}">'
    )


def is_valid(session, candidate):
    if not session or not candidate:
        return False
    return hmac.compare_digest(session["csrf"], candidate)


def require_csrf(session, candidate):
    if not is_valid(session, candidate):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")


def extract(request):
    """Pull the CSRF token from form body or header."""
    return request.headers.get("X-CSRF-Token", "")


# Public alias used by routes.
get_token = token_for