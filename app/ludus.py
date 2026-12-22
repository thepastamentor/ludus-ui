"""Thin typed client for the Ludus HTTP API.

Every method maps to exactly one explicit Ludus endpoint. No arbitrary path
forwarding. All requests use the caller's own API key (supplied per request),
passed as the X-API-KEY header. `admin=True` routes the call to the localhost
admin API (8081) which only accepts admin-only mutations.
"""
from __future__ import annotations

from urllib.parse import quote

import httpx

from .config import settings

_VERIFY = False  # Ludus API uses a self-signed cert on loopback


class LudusError(Exception):
    """Raised when Ludus returns a non-2xx response."""

    def __init__(self, status, message, detail=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.detail = detail

    def __str__(self):
        return self.message


def _base(admin):
    return settings.admin_url if admin else settings.api_url


def _request(method, path, api_key, *, admin=False, query=None, json_body=None,
             data=None, files=None, raw=False):
    url = f"{_base(admin)}/{path.lstrip('/')}"
    headers = {"X-API-KEY": api_key}
    with httpx.Client(verify=_VERIFY, timeout=60) as client:
        resp = client.request(
            method, url, headers=headers,
            params=query, json=json_body, data=data, files=files,
        )
    if resp.status_code >= 400:
        detail = resp.text[:500]
        try:
            detail = resp.json()
        except Exception:
            pass
        raise LudusError(resp.status_code, f"Ludus API error {resp.status_code}", detail)
    if raw:
        return resp
    ct = resp.headers.get("content-type", "")
    if "json" in ct:
        return resp.json()
    return resp.text


# --------------------------------------------------------------------------
# Authentication / users
# --------------------------------------------------------------------------

def whoami(api_key, user_id=None):
    # The whoami endpoint returns a JSON-encoded *string* (not application/json).
    import json
    query = {"userID": user_id} if user_id else None
    raw = _request("GET", "/whoami", api_key, query=query, raw=True)
    return json.loads(raw.content.decode("utf-8"))


def get_default_range(api_key):
    return _request("GET", "/user/default-range", api_key)


def list_users(api_key):
    return _request("GET", "/user/all", api_key)


def create_user(api_key, name, user_id, is_admin, email):
    return _request("POST", "/user", api_key, admin=True, json_body={
        "name": name, "userID": user_id, "isAdmin": is_admin, "email": email,
    })


def delete_user(api_key, user_id, delete_default_range=False):
    return _request("DELETE", f"/user/{quote(user_id, safe='')}", api_key, admin=True,
                    query={"deleteDefaultRange": delete_default_range})


def reset_api_key(api_key, user_id=None):
    query = {"userID": user_id} if user_id else None
    return _request("GET", "/user/apikey", api_key, query=query)


# --------------------------------------------------------------------------
# Ranges
# --------------------------------------------------------------------------

def list_ranges_accessible(api_key, user_id=None):
    query = {"userID": user_id} if user_id else None
    return _request("GET", "/ranges/accessible", api_key, query=query)


def list_blueprints(api_key):
    return _request("GET", "/blueprints", api_key)


def install_blueprint_deps(api_key, blueprint_id):
    # blueprint IDs contain a slash (e.g. "ludus-source-bsl/goad") and must be
    # URL-encoded in the path.
    bid = quote(blueprint_id, safe="")
    return _request("POST", f"/blueprints/{bid}/install", api_key, json_body={})


def import_blueprint(api_key, archive_bytes, filename):
    files = {"archive": (filename, archive_bytes, "application/gzip")}
    return _request("POST", "/blueprints/import", api_key, files=files)


def create_blueprint_from_range(api_key, blueprint_id, name, range_id, description=""):
    return _request("POST", "/blueprints/from-range", api_key, json_body={
        "blueprintID": blueprint_id, "name": name, "rangeID": range_id,
        "description": description})


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------

def list_sources(api_key):
    return _request("GET", "/sources", api_key)


def get_source_catalog(api_key, source_id):
    return _request("GET", f"/sources/{quote(source_id, safe='')}/catalog", api_key)


def create_source(api_key, url, ref=None, source_id=None):
    data = {"type": "git", "url": url}
    if ref:
        data["ref"] = ref
    if source_id:
        data["id"] = source_id
    return _request("POST", "/sources", api_key, data=data)


def sync_source(api_key, source_id):
    return _request("POST", f"/sources/{quote(source_id, safe='')}/sync", api_key,
                    json_body={})


def delete_source(api_key, source_id):
    return _request("DELETE", f"/sources/{quote(source_id, safe='')}", api_key)


def list_all_ranges(api_key, user_id=None):
    query = {"userID": user_id} if user_id else None
    return _request("GET", "/range/all", api_key, query=query)


def get_range(api_key, range_id=None, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    return _request("GET", "/range", api_key, query=query or None)


def create_range(api_key, name, range_id, description="", purpose="", blueprint_id=None):
    body = {"name": name, "rangeID": range_id, "description": description,
            "purpose": purpose}
    if blueprint_id:
        body["blueprintID"] = blueprint_id
    return _request("POST", "/ranges/create", api_key, admin=True, json_body=body)


def delete_range(api_key, range_id=None, force=False):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    query["force"] = force
    return _request("DELETE", "/range", api_key, admin=True, query=query)


def assign_range(api_key, user_id, range_id):
    return _request("POST", f"/ranges/assign/{quote(user_id, safe='')}/{quote(range_id, safe='')}",
                    api_key)


def revoke_range(api_key, user_id, range_id):
    return _request("DELETE", f"/ranges/revoke/{quote(user_id, safe='')}/{quote(range_id, safe='')}",
                    api_key)


def list_range_users(api_key, range_id):
    return _request("GET", f"/ranges/{quote(range_id, safe='')}/users", api_key)


# --------------------------------------------------------------------------
# Power state
# --------------------------------------------------------------------------

def power_on(api_key, machines, range_id=None, user_id=None):
    return _range_power(api_key, "/range/poweron", machines, range_id, user_id)


def power_off(api_key, machines, range_id=None, user_id=None):
    return _range_power(api_key, "/range/poweroff", machines, range_id, user_id)


def _range_power(api_key, path, machines, range_id, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    return _request("PUT", path, api_key, query=query or None,
                    json_body={"machines": machines})


# --------------------------------------------------------------------------
# Range config
# --------------------------------------------------------------------------

def get_range_config(api_key, range_id=None, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    return _request("GET", "/range/config", api_key, query=query or None)


def get_example_config(api_key):
    return _request("GET", "/range/config/example", api_key)


def update_range_config(api_key, yaml_text, range_id=None, force=False, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    files = {"file": ("range-config.yml", yaml_text.encode("utf-8"), "text/yaml")}
    data = {"force": "true" if force else "false"}
    return _request("PUT", "/range/config", api_key, query=query or None,
                    data=data, files=files)


# --------------------------------------------------------------------------
# Deploy / logs
# --------------------------------------------------------------------------

def deploy_range(api_key, range_id=None, tags="all", force=False, limit=None, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    body = {"tags": tags, "force": force}
    if limit:
        body["limit"] = limit
    return _request("POST", "/range/deploy", api_key, query=query or None, json_body=body)


def abort_deploy(api_key, range_id=None, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    return _request("POST", "/range/abort", api_key, query=query or None)


def get_range_logs(api_key, range_id=None, cursor=None, tail=100, user_id=None):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    if cursor is not None:
        query["cursor"] = cursor
    query["tail"] = tail
    return _request("GET", "/range/logs", api_key, query=query)


def list_log_history(api_key, range_id=None):
    query = {"rangeID": range_id} if range_id else None
    return _request("GET", "/range/logs/history", api_key, query=query)


def get_log_history(api_key, log_id):
    return _request("GET", f"/range/logs/history/{quote(log_id, safe='')}", api_key)


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------

def list_templates(api_key):
    return _request("GET", "/templates", api_key)


def build_templates(api_key, templates, parallel=1):
    return _request("POST", "/templates", api_key,
                    json_body={"templates": templates, "parallel": parallel})


def template_status(api_key):
    return _request("GET", "/templates/status", api_key)


def template_logs(api_key, cursor=None, tail=100):
    query = {}
    if cursor is not None:
        query["cursor"] = cursor
    query["tail"] = tail
    return _request("GET", "/templates/logs", api_key, query=query)


def template_log_history(api_key):
    return _request("GET", "/templates/logs/history", api_key)


def template_log_by_id(api_key, log_id):
    return _request("GET", f"/templates/logs/history/{log_id}", api_key)


# --------------------------------------------------------------------------
# Snapshots / testing
# --------------------------------------------------------------------------

def _range_query(range_id, user_id):
    query = {}
    if range_id:
        query["rangeID"] = range_id
    if user_id:
        query["userID"] = user_id
    return query or None


def list_snapshots(api_key, range_id=None, user_id=None):
    return _request("GET", "/snapshots/list", api_key, query=_range_query(range_id, user_id))


def create_snapshot(api_key, range_id=None, name="", description="", vmids=None,
                    include_ram=True, user_id=None):
    body = {"name": name, "description": description,
            "vmids": vmids or [], "includeRAM": include_ram}
    return _request("POST", "/snapshots/create", api_key,
                    query=_range_query(range_id, user_id), json_body=body)


def rollback_snapshot(api_key, range_id=None, name=None, vmids=None, user_id=None):
    body = {"name": name, "vmids": vmids or []}
    return _request("POST", "/snapshots/rollback", api_key,
                    query=_range_query(range_id, user_id), json_body=body)


def remove_snapshot(api_key, range_id=None, name=None, vmids=None, user_id=None):
    body = {"name": name, "vmids": vmids or []}
    return _request("POST", "/snapshots/remove", api_key,
                    query=_range_query(range_id, user_id), json_body=body)


def testing_start(api_key, range_id=None, user_id=None):
    return _request("PUT", "/testing/start", api_key, query=_range_query(range_id, user_id))


def testing_stop(api_key, range_id=None, force=False, user_id=None):
    return _request("PUT", "/testing/stop", api_key, query=_range_query(range_id, user_id),
                    json_body={"force": force})


# --------------------------------------------------------------------------
# Groups
# --------------------------------------------------------------------------

def list_groups(api_key):
    return _request("GET", "/groups", api_key)


def create_group(api_key, name, description=""):
    return _request("POST", "/groups", api_key, json_body={
        "name": name, "description": description})


def delete_group(api_key, name):
    return _request("DELETE", f"/groups/{quote(name, safe='')}", api_key)


def list_group_members(api_key, name):
    return _request("GET", f"/groups/{quote(name, safe='')}/users", api_key)


def add_group_users(api_key, name, user_ids, managers=None):
    return _request("POST", f"/groups/{quote(name, safe='')}/users", api_key,
                    json_body={"userIDs": user_ids, "managers": managers or []})


def remove_group_users(api_key, name, user_ids):
    return _request("DELETE", f"/groups/{quote(name, safe='')}/users", api_key,
                    json_body={"userIDs": user_ids})


def list_group_ranges(api_key, name):
    return _request("GET", f"/groups/{quote(name, safe='')}/ranges", api_key)


def add_group_ranges(api_key, name, range_ids):
    return _request("POST", f"/groups/{quote(name, safe='')}/ranges", api_key,
                    json_body={"rangeIDs": range_ids})


def remove_group_ranges(api_key, name, range_ids):
    return _request("DELETE", f"/groups/{quote(name, safe='')}/ranges", api_key,
                    json_body={"rangeIDs": range_ids})


# --------------------------------------------------------------------------
# Downloads
# --------------------------------------------------------------------------

def wireguard_config(api_key):
    return _get_text_download(api_key, "/user/wireguard", None, None, "wg0.conf",
                              nested_key="wireGuardConfig")


def ansible_inventory(api_key, range_id=None, user_id=None):
    return _get_text_download(api_key, "/range/ansibleinventory", range_id, user_id,
                              "inventory.ini")


def ssh_config(api_key, range_id=None, user_id=None):
    return _get_text_download(api_key, "/range/sshconfig", range_id, user_id, "ssh_config")


def rdp_configs(api_key, range_id=None, user_id=None):
    return _get_raw_download(api_key, "/range/rdpconfigs", range_id, user_id,
                             "rdp_configs.zip")


def etchosts(api_key, range_id=None, user_id=None):
    return _get_text_download(api_key, "/range/etchosts", range_id, user_id, "hosts")


def _get_text_download(api_key, path, range_id, user_id, fallback_name, nested_key=None):
    """Download endpoints wrap the text in a JSON envelope; unwrap it."""
    import json
    query = _range_query(range_id, user_id)
    resp = _request("GET", path, api_key, query=query, raw=True)
    data = json.loads(resp.content.decode("utf-8"))
    text = data.get("result", "")
    if isinstance(text, dict) and nested_key:
        text = text.get(nested_key, "")
    return text.encode("utf-8"), "text/plain", fallback_name


def _get_raw_download(api_key, path, range_id, user_id, fallback_name):
    query = _range_query(range_id, user_id)
    resp = _request("GET", path, api_key, query=query, raw=True)
    return resp.content, resp.headers.get("content-type", "application/octet-stream"), fallback_name