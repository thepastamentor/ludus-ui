"""Server-side session store.

The browser only ever holds an opaque session id in an HttpOnly, Secure,
SameSite=Strict cookie. The API key, the whoami snapshot, the CSRF token and the
expiry all live server-side in this store and never reach the browser.
"""
import secrets
import threading
import time

from .config import settings


class SessionStore:
    def __init__(self, ttl_seconds=None):
        self._ttl = ttl_seconds or settings.session_ttl_seconds
        self._sessions = {}
        self._lock = threading.Lock()

    def create(self, api_key, whoami):
        sid = secrets.token_urlsafe(32)
        with self._lock:
            self._purge_locked()
            self._sessions[sid] = {
                "api_key": api_key,
                "whoami": whoami,
                "csrf": secrets.token_urlsafe(32),
                "created": time.time(),
                "expires": time.time() + self._ttl,
            }
        return sid

    def get(self, sid):
        if not sid:
            return None
        with self._lock:
            rec = self._sessions.get(sid)
            if not rec:
                return None
            if time.time() > rec["expires"]:
                self._sessions.pop(sid, None)
                return None
            rec["expires"] = time.time() + self._ttl  # sliding expiry
            return rec

    def delete(self, sid):
        with self._lock:
            self._sessions.pop(sid, None)

    def _purge_locked(self):
        now = time.time()
        for sid in [s for s, r in self._sessions.items() if now > r["expires"]]:
            self._sessions.pop(sid, None)


# Module-level singleton.
store = SessionStore()