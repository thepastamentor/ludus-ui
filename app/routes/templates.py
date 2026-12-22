"""VM templates: list, build, status, logs."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import ludus
from ..csrf import require_csrf
from ..deps import require_session
from ..helpers import csrf_field, error_text, flash_error, flash_success, get_flashed

router = APIRouter()


def render(request, name, **ctx):
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/templates", response_class=HTMLResponse)
def templates_page(request: Request, session=Depends(require_session)):
    try:
        templates = ludus.list_templates(session["api_key"]) or []
        status = ludus.template_status(session["api_key"]) or []
    except ludus.LudusError as e:
        return render(request, "templates.html", session=session, templates=[],
                      status=[], error=str(e))
    return render(request, "templates.html", session=session, templates=templates,
                  status=status)


@router.post("/templates/build")
def templates_build(request: Request, session=Depends(require_session),
                    names: str = Form(""), parallel: int = Form(1),
                    csrf_token: str = Form("")):
    require_csrf(session, csrf_token)
    selected = [n.strip() for n in names.split(",") if n.strip()] or ["all"]
    try:
        ludus.build_templates(session["api_key"], selected, parallel=parallel)
        flash_success(session, f"Template build started for {', '.join(selected)}.")
    except ludus.LudusError as e:
        flash_error(session, f"Build failed: {error_text(e)}")
    return RedirectResponse("/templates", status_code=303)


@router.get("/templates/logs/partial", response_class=HTMLResponse)
def templates_logs_partial(request: Request, cursor: int = 0,
                           session=Depends(require_session)):
    try:
        data = ludus.template_logs(session["api_key"], cursor=cursor)
    except ludus.LudusError:
        # No packer log yet (e.g. the user has never built a template): show a
        # benign empty state and keep polling so a new build shows up.
        return render(request, "_tlogs.html", logs="No template build logs yet.", cursor=cursor)
    text = data.get("result", "") if isinstance(data, dict) else str(data)
    new_cursor = data.get("cursor", cursor) if isinstance(data, dict) else cursor
    return render(request, "_tlogs.html", logs=text, cursor=new_cursor)