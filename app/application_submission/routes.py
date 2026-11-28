"""HTTP routes for the final review and the one-shot submission (Milestone 9).

Server-rendered Jinja2 plain forms (POST then redirect) plus JSON for API clients. Loading
or refreshing a page (GET) never inspects the browser, claims or submits anything: only
``POST /submissions/{id}/confirm`` can lead to a click, and only with every explicit
confirmation and the binding digest of the exact preview. The client never supplies a
state, selector, status, evidence or approval flag.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.application_submission.models import ConfirmSubmissionRequest, ReconcileRequest
from app.application_submission.repository import DuplicateSubmissionError
from app.application_submission.service import (
    ApplicationSubmissionService,
    SubmissionError,
    SubmissionNotFoundError,
)

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
MAX_BODY_BYTES = 200_000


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


async def _form_lists(request: Request) -> dict[str, list[str]]:
    return parse_qs((await _body(request)).decode("utf-8", "replace"), keep_blank_values=True)


def _first(data: dict[str, list[str]], key: str) -> str:
    return (data.get(key) or [""])[0]


def _status_for(error: Exception) -> int:
    return 404 if isinstance(error, SubmissionNotFoundError) else 409


def build_router(get_service: Callable[[], ApplicationSubmissionService]) -> APIRouter:
    """``get_service`` is resolved per request so tests can swap the service."""
    router = APIRouter()

    def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, name, context, status_code=status_code)

    def fail(request: Request, error: Exception, submission_id: str | None = None):
        status_code = _status_for(error)
        message = str(error)
        if not _wants_html(request) and not _is_form(request):
            raise HTTPException(status_code=status_code, detail=message) from error
        if submission_id is not None:
            try:
                return render(request, "application_submission/submission.html",
                              {"view": get_service().view(submission_id), "error": message}, status_code)
            except SubmissionError:
                pass
        return render(request, "application_submission/error.html", {"message": message}, status_code)

    @router.get("/submissions/new", response_class=HTMLResponse)
    def new_submission_page(request: Request) -> HTMLResponse:
        return render(request, "application_submission/new.html", {"error": None})

    @router.post("/submissions")
    async def prepare_submission(request: Request):
        _check_origin(request)
        form = _is_form(request)
        if form:
            execution_id = _first(await _form_lists(request), "execution_id").strip()
        else:
            try:
                payload = json.loads((await _body(request)).decode("utf-8", "replace") or "{}")
            except ValueError:
                payload = {}
            execution_id = str(payload.get("execution_id", "")).strip() if isinstance(payload, dict) else ""
        if not execution_id:
            raise HTTPException(status_code=422, detail="An execution id is required.")
        try:
            view = await run_in_threadpool(get_service().prepare, execution_id)
        except (SubmissionError, DuplicateSubmissionError) as error:
            return fail(request, error)
        if form:
            return RedirectResponse(f"/submissions/{view.submission_id}", status_code=303)
        return Response(view.model_dump_json(), status_code=201, media_type="application/json",
                        headers={"Location": f"/submissions/{view.submission_id}"})

    @router.get("/submissions/{submission_id}")
    def get_submission(request: Request, submission_id: str):
        try:
            view = get_service().view(submission_id)
        except SubmissionError as error:
            return fail(request, error)
        if _wants_html(request):
            return render(request, "application_submission/submission.html", {"view": view, "error": None})
        return view

    @router.post("/submissions/{submission_id}/confirm")
    async def confirm_submission(request: Request, submission_id: str):
        _check_origin(request)
        form = _is_form(request)
        try:
            if form:
                data = await _form_lists(request)
                confirmation = ConfirmSubmissionRequest(
                    confirm_reviewed=_first(data, "confirm_reviewed") == "yes",
                    confirm_target_correct=_first(data, "confirm_target_correct") == "yes",
                    confirm_submit=_first(data, "confirm_submit") == "yes",
                    binding_digest=_first(data, "binding_digest"),
                    attested_manual_fields=data.get("attested_manual_fields", []))
            else:
                body = (await _body(request)).decode("utf-8", "replace")
                confirmation = (ConfirmSubmissionRequest.model_validate_json(body) if body.strip()
                                else ConfirmSubmissionRequest())
        except (ValueError, ValidationError):
            raise HTTPException(status_code=422, detail="Malformed confirmation.") from None
        try:
            view = await run_in_threadpool(get_service().confirm, submission_id, confirmation)
        except (SubmissionError, DuplicateSubmissionError) as error:
            return fail(request, error, submission_id)
        if form:
            return RedirectResponse(f"/submissions/{submission_id}", status_code=303)
        return view

    @router.post("/submissions/{submission_id}/cancel")
    async def cancel_submission(request: Request, submission_id: str):
        _check_origin(request)
        try:
            view = await run_in_threadpool(get_service().cancel, submission_id)
        except SubmissionError as error:
            return fail(request, error, submission_id)
        if _is_form(request):
            return RedirectResponse(f"/submissions/{submission_id}", status_code=303)
        return view

    @router.post("/submissions/{submission_id}/reconcile")
    async def reconcile_submission(request: Request, submission_id: str):
        _check_origin(request)
        form = _is_form(request)
        try:
            if form:
                data = await _form_lists(request)
                reconcile = ReconcileRequest(outcome=_first(data, "outcome"),  # type: ignore[arg-type]
                                             confirm=_first(data, "confirm") == "yes")
            else:
                reconcile = ReconcileRequest.model_validate_json((await _body(request)).decode("utf-8", "replace"))
        except (ValueError, ValidationError):
            raise HTTPException(status_code=422, detail="Malformed reconciliation.") from None
        try:
            view = await run_in_threadpool(get_service().reconcile, submission_id, reconcile)
        except SubmissionError as error:
            return fail(request, error, submission_id)
        if form:
            return RedirectResponse(f"/submissions/{submission_id}", status_code=303)
        return view

    return router
