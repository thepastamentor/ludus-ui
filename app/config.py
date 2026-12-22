"""Runtime configuration for ludus-ui.

All values come from environment variables so the deployed app (running on the
Ludus server) and local development can point at the right API. Nothing here
reads from `.env`; secrets (API keys) never enter the running app.
"""
import os


def _bool(name, default=False):
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


def _int(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Settings:
    # Network / serving
    host = os.getenv("LUDUSUI_HOST", "0.0.0.0")
    port = _int("LUDUSUI_PORT", 8443)

    # Where the Ludus API lives. The app runs on the Ludus server, so these
    # default to loopback. For local development, override with the server IP.
    api_url = os.getenv("LUDUSUI_API_URL", "https://127.0.0.1:8080/api/v2")
    admin_url = os.getenv("LUDUSUI_ADMIN_URL", "https://127.0.0.1:8081/api/v2")

    # TLS (uvicorn terminates TLS directly)
    tls_cert = os.getenv("LUDUSUI_TLS_CERT", "/opt/ludus-ui/certs/ludusui.crt")
    tls_key = os.getenv("LUDUSUI_TLS_KEY", "/opt/ludus-ui/certs/ludusui.key")

    # Session cookie
    cookie_name = os.getenv("LUDUSUI_COOKIE", "ludusui_session")
    session_ttl_seconds = _int("LUDUSUI_SESSION_TTL", 12 * 60 * 60)

    # CSP: scripts come only from 'self' (no inline). Inline styles allowed for
    # the small style="" attributes used in forms.
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )


settings = Settings()