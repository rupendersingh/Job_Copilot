"""HTTP routes for the local application history (Milestone 10).

Server-rendered Jinja2 plain forms (POST then redirect) plus JSON for API clients.
These routes are read-only except for the user's own outcome report. They never
start, retry or restart a workflow, never touch a browser, and never change a
technical state.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.application_tracking.models import UserReportRequest
from app.application_tracking.service import ApplicationTrackingService, RunNotFoundError, TrackingError

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
MAX_BODY_BYTES = 20_000


def _wants_html(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


def _is_form(request: Request) -> bool:
    return request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded")


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and urlparse(origin).netloc != request.headers.get("host", ""):
        raise HTTPException(status_code=403, detail="Cross-origin requests are not accepted.")


async def _body(request: Request) -> bytes:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Request body too large.")
    return body


def build_router(get_service: Callable[[], ApplicationTrackingService]) -> APIRouter:
    """``get_service`` is resolved per request so tests can swap the service."""
    router = APIRouter()

    def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, name, context, status_code=status_code)

    def fail(request: Request, error: Exception, status_code: int):
        if not _wants_html(request) and not _is_form(request):
            raise HTTPException(status_code=status_code, detail=str(error)) from error
        return render(request, "application_tracking/error.html", {"message": str(error)}, status_code)

    @router.get("/applications")
    def application_history(request: Request):
        view = get_service().history()
        if _wants_html(request):
            return render(request, "application_tracking/history.html", {"view": view})
        return view

    @router.get("/applications/{run_id}")
    def application_detail(request: Request, run_id: str):
        try:
            view = get_service().detail(run_id)
        except RunNotFoundError as error:
            return fail(request, error, 404)
        if _wants_html(request):
            return render(request, "application_tracking/detail.html", {"view": view, "error": None})
        return view

    @router.post("/applications/{run_id}/report")
    async def report_outcome(request: Request, run_id: str):
        _check_origin(request)
        form = _is_form(request)
        try:
            if form:
                data = parse_qs((await _body(request)).decode("utf-8", "replace"), keep_blank_values=True)
                report = UserReportRequest(status=(data.get("status") or [""])[0],  # type: ignore[arg-type]
                                           note=(data.get("note") or [""])[0])
            else:
                report = UserReportRequest.model_validate_json((await _body(request)).decode("utf-8", "replace"))
        except (ValueError, ValidationError):
            if form:
                try:
                    view = get_service().detail(run_id)
                except RunNotFoundError as error:
                    return fail(request, error, 404)
                return render(request, "application_tracking/detail.html",
                              {"view": view, "error": "The report is invalid: choose one of the offered statuses and "
                                                      "keep the note short and plain."}, 422)
            raise HTTPException(status_code=422, detail="Malformed report.") from None
        try:
            view = get_service().report(run_id, report)
        except RunNotFoundError as error:
            return fail(request, error, 404)
        except TrackingError as error:
            return fail(request, error, 409)
        if form:
            return RedirectResponse(f"/applications/{run_id}", status_code=303)
        return view

    return router
