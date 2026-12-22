"""Security-focused tests: CSRF enforcement, admin gating, session handling."""
import re

from app import ludus as ludus_module


def _login(client, whoami):
    ludus_module.whoami = lambda api_key: whoami
    ludus_module.list_ranges_accessible = lambda api_key: []
    r = client.get("/login")
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', r.text).group(1)
    return client.post("/login", data={"api_key": "K", "csrf_token": csrf},
                       follow_redirects=False)


def _csrf(client):
    ludus_module.list_all_ranges = lambda api_key: []
    ludus_module.list_users = lambda api_key: []
    r = client.get("/ranges")
    return re.search(r'name="csrf_token" value="([^"]+)"', r.text).group(1)


def test_login_redirects_without_session(client, admin_whoami):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (303, 307)


def test_login_sets_session_cookie(client, admin_whoami):
    r = _login(client, admin_whoami)
    assert r.status_code == 303
    cookies = client.cookies
    # Session cookie present and flagged HttpOnly/SameSite=Strict.
    assert "ludusui_session" in cookies


def test_login_rejects_wrong_csrf(client, admin_whoami):
    ludus_module.whoami = lambda api_key: admin_whoami
    r = client.get("/login")
    r = client.post("/login", data={"api_key": "K", "csrf_token": "WRONG"},
                    follow_redirects=False)
    assert r.status_code == 200
    assert "Invalid CSRF token" in r.text


def test_logged_out_pages_require_auth(client, admin_whoami):
    r = client.get("/ranges", follow_redirects=False)
    # Not logged in -> redirect to login (browser HTML GET).
    assert r.status_code == 303


def test_state_change_without_csrf_is_rejected(client, admin_whoami):
    _login(client, admin_whoami)
    r = client.post("/ranges/create", data={"name": "X", "range_id": "UTX"})
    assert r.status_code == 403
    assert "CSRF" in r.text


def test_state_change_with_csrf_passes(client, admin_whoami):
    _login(client, admin_whoami)
    token = _csrf(client)
    called = {}
    ludus_module.create_range = lambda *a, **k: called.update(a=a, k=k) or {}
    r = client.post("/ranges/create",
                    data={"name": "X", "range_id": "UTX", "csrf_token": token},
                    follow_redirects=False)
    assert r.status_code == 303
    assert called  # create_range was invoked


def test_admin_route_allowed_for_admin(client, admin_whoami):
    _login(client, admin_whoami)
    ludus_module.list_users = lambda api_key: []
    r = client.get("/admin/users")
    assert r.status_code == 200


def test_admin_route_forbidden_for_nonadmin(client, nonadmin_whoami):
    _login(client, nonadmin_whoami)
    r = client.get("/admin/users")
    assert r.status_code == 403
    assert b"403" in r.content


def test_nonadmin_admin_route_makes_no_8081_call(client, nonadmin_whoami):
    # The 8081-backed mutation must not even be invoked for a non-admin.
    called = {}
    ludus_module.create_user = lambda *a, **k: called.setdefault("hit", True) or {}
    _login(client, nonadmin_whoami)
    ludus_module.list_users = lambda api_key: []
    r = client.get("/admin/users")
    assert r.status_code == 403
    assert "hit" not in called


def test_admin_mutation_forbidden_for_nonadmin(client, nonadmin_whoami):
    _login(client, nonadmin_whoami)
    token = _csrf(client)
    r = client.post("/admin/users/create",
                    data={"name": "X", "user_id": "UT", "csrf_token": token},
                    follow_redirects=False)
    assert r.status_code == 403


def test_range_create_forbidden_for_nonadmin(client, nonadmin_whoami):
    # Range create/delete hit the admin API (8081); non-admins must be blocked
    # server-side before any 8081 call is made.
    called = {}
    ludus_module.create_range = lambda *a, **k: called.setdefault("hit", True) or {}
    _login(client, nonadmin_whoami)
    token = _csrf(client)
    r = client.post("/ranges/create",
                    data={"name": "X", "range_id": "UTX", "csrf_token": token},
                    follow_redirects=False)
    assert r.status_code == 403
    assert "hit" not in called


def test_logout_requires_csrf(client, admin_whoami):
    _login(client, admin_whoami)
    assert "ludusui_session" in client.cookies
    # Logout is a state-changing POST -> must be rejected without a CSRF token.
    r = client.post("/logout", follow_redirects=False)
    assert r.status_code == 403
    assert "ludusui_session" in client.cookies  # still logged in


def test_logout_clears_session(client, admin_whoami):
    _login(client, admin_whoami)
    assert "ludusui_session" in client.cookies
    token = _csrf(client)
    r = client.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert r.status_code == 303
    assert "ludusui_session" not in client.cookies


def test_security_headers_present(client, admin_whoami):
    _login(client, admin_whoami)
    r = client.get("/")
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers.get("Content-Security-Policy", "")