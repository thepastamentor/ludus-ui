import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ludus as ludus_module
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    """TestClient with the Ludus API layer mocked out."""
    # Ensure no accidental real network calls.
    for name in dir(ludus_module):
        if name.startswith("_") or name in {"settings", "httpx", "LudusError"}:
            continue
        attr = getattr(ludus_module, name)
        if callable(attr) and not name.startswith("_"):
            monkeypatch.setattr(ludus_module, name, _stub_call(name))
    with TestClient(app) as c:
        yield c


def _stub_call(name):
    def _f(*args, **kwargs):
        return {}
    return _f


@pytest.fixture()
def admin_whoami():
    return {"user": {"userID": "ADM", "name": "admin", "isAdmin": True,
                     "proxmoxUsername": "admin", "ranges": [], "quotaRAM": 0,
                     "quotaCPU": 0, "quotaStorage": 0, "quotaVMs": 0,
                     "quotaRanges": 0, "defaultRangeID": "ADM"}}

@pytest.fixture()
def nonadmin_whoami():
    return {"user": {"userID": "USR", "name": "user", "isAdmin": False,
                     "proxmoxUsername": "user", "ranges": [], "quotaRAM": 0,
                     "quotaCPU": 0, "quotaStorage": 0, "quotaVMs": 0,
                     "quotaRanges": 0, "defaultRangeID": "USR"}}


def login(client, api_key="ANYKEY"):
    """Helper: drive the login flow (double-submit CSRF) and return session."""
    r = client.get("/login")
    assert r.status_code == 200
    body = r.text
    import re
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', body).group(1)
    # GET /login set the login csrf cookie via the client cookie jar.
    r = client.post("/login", data={"api_key": api_key, "csrf_token": csrf},
                    follow_redirects=False)
    assert r.status_code == 303, r.text
    return client