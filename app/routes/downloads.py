"""Downloads: WireGuard config, inventory, SSH/RDP configs, /etc/hosts."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from .. import ludus
from ..deps import impersonating_user, require_session
from ..helpers import flash_error

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/downloads", response_class=HTMLResponse)
def downloads_page(request: Request, session=Depends(require_session)):
    return render(request, "downloads.html", session=session)


def _serve(content, ctype, filename):
    return Response(content=content, media_type=ctype,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def _download(request, session, fn):
    try:
        return fn()
    except ludus.LudusError as e:
        flash_error(session, f"Download unavailable: {e.message}")
        return RedirectResponse("/downloads", status_code=303)


@router.get("/downloads/wireguard")
def download_wireguard(request: Request, session=Depends(require_session)):
    def _f():
        resp = ludus.wireguard_config(session["api_key"])
        return _serve(resp.content, resp.headers.get("content-type", "text/plain"), "wg0.conf")
    return _download(request, session, _f)


@router.get("/downloads/inventory")
def download_inventory(request: Request, range_id: str = "", session=Depends(require_session)):
    viewing = impersonating_user(session)
    def _f():
        content, ctype, disp, name = ludus.ansible_inventory(session["api_key"], range_id or None, user_id=viewing)
        return _serve(content, ctype, name)
    return _download(request, session, _f)


@router.get("/downloads/sshconfig")
def download_sshconfig(request: Request, range_id: str = "", session=Depends(require_session)):
    viewing = impersonating_user(session)
    def _f():
        content, ctype, disp, name = ludus.ssh_config(session["api_key"], range_id or None, user_id=viewing)
        return _serve(content, ctype, name)
    return _download(request, session, _f)


@router.get("/downloads/rdpconfigs")
def download_rdpconfigs(request: Request, range_id: str = "", session=Depends(require_session)):
    viewing = impersonating_user(session)
    def _f():
        content, ctype, disp, name = ludus.rdp_configs(session["api_key"], range_id or None, user_id=viewing)
        return _serve(content, ctype, name)
    return _download(request, session, _f)


@router.get("/downloads/etchosts")
def download_etchosts(request: Request, range_id: str = "", session=Depends(require_session)):
    viewing = impersonating_user(session)
    def _f():
        content, ctype, disp, name = ludus.etchosts(session["api_key"], range_id or None, user_id=viewing)
        return _serve(content, ctype, name)
    return _download(request, session, _f)