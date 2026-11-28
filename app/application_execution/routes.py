"""HTTP routes for starting, previewing, confirming and cancelling one fill operation.

Server-rendered Jinja2 plain forms (POST then redirect) plus JSON for API clients.
A client sends only an approval artifact (or a review id whose own artifact the
server looks up) and explicit confirmations. Statuses, selectors, values and
approval flags are never accepted from the client.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from app.application_execution.approval_gate import ApprovalGateError
from app.application_execution.models import ConfirmRequest
from app.application_execution.service import (
    ApplicationExecutionService,
    ConfirmationRequiredError,
    ExecutionBusyError,
    ExecutionError,
    ExecutionNotFoundError,
    ExecutionStateError,
)
from app.mapping_review.service import MappingReviewService, ReviewError

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
MAX_BODY_BYTES = 2_000_000
_GATE_STATUS = {"token_invalid": 403, "unknown_review": 404, "expired": 410, "not_complete": 409, "invalidated": 409,
                "missing_artifact": 422, "artifact_malformed": 422}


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


async def _form(request: Request) -> dict[str, str]:
    parsed = parse_qs((await _body(request)).decode("utf-8", "replace"), keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def _status_for(error: Exception) -> int:
    if isinstance(error, ApprovalGateError):
        return _GATE_STATUS.get(error.reason, 409)
    if isinstance(error, ExecutionNotFoundError):
        return 404
    if isinstance(error, (ExecutionBusyError, ExecutionStateError, ConfirmationRequiredError)):
        return 409
    return 400


def build_router(get_service: Callable[[], ApplicationExecutionService],
                 get_review_service: Callable[[], MappingReviewService]) -> APIRouter:
    """``get_*`` are resolved per request so tests can swap the services."""
    router = APIRouter()

    def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, name, context, status_code=status_code)

    def fail(request: Request, error: Exception, execution_id: str | None = None):
        status_code = _status_for(error)
        message = str(error)
        if not _wants_html(request) and not _is_form(request):
            detail: object = (
                {"reason": error.reason, "message": message} if isinstance(error, ApprovalGateError) else message)
            raise HTTPException(status_code=status_code, detail=detail) from error
        if execution_id is not None:
            try:
                return render(request, "application_execution/execution.html",
                              {"view": get_service().view(execution_id), "error": message}, status_code)
            except ExecutionError:
                pass
        return render(request, "application_execution/error.html", {"message": message}, status_code)

    @router.get("/executions/new", response_class=HTMLResponse)
    def new_execution_page(request: Request) -> HTMLResponse:
        return render(request, "application_execution/new.html", {"error": None})

    @router.post("/executions")
    async def start_execution(request: Request):
        _check_origin(request)
        form = _is_form(request)
        raw: object = None
        try:
            if form:
                data = await _form(request)
                if data.get("review_id", "").strip():
                    raw = get_review_service().view(data["review_id"].strip()).approval
                elif data.get("artifact_json", "").strip():
                    raw = json.loads(data["artifact_json"])
            else:
                body = (await _body(request)).decode("utf-8", "replace")
                raw = json.loads(body) if body.strip() else None
        except ReviewError as error:
            return fail(request, ApprovalGateError("unknown_review", str(error)))
        except ValueError:
            return fail(request, ApprovalGateError("artifact_malformed", "The approval artifact is not valid JSON."))
        try:
            view = await run_in_threadpool(get_service().start, raw)
        except (ApprovalGateError, ExecutionError) as error:
            return fail(request, error)
        if form:
            return RedirectResponse(f"/executions/{view.execution_id}", status_code=303)
        return Response(view.model_dump_json(), status_code=201, media_type="application/json",
                        headers={"Location": f"/executions/{view.execution_id}"})

    @router.get("/executions/{execution_id}")
    def get_execution(request: Request, execution_id: str):
        try:
            view = get_service().view(execution_id)
        except ExecutionError as error:
            return fail(request, error)
        if _wants_html(request):
            return render(request, "application_execution/execution.html", {"view": view, "error": None})
        return view

    @router.post("/executions/{execution_id}/confirm")
    async def confirm_execution(request: Request, execution_id: str):
        _check_origin(request)
        form = _is_form(request)
        try:
            if form:
                data = await _form(request)
                confirmation = ConfirmRequest(confirm_fill=data.get("confirm_fill") == "yes",
                                              confirm_upload=data.get("confirm_upload") == "yes")
            else:
                body = (await _body(request)).decode("utf-8", "replace")
                confirmation = ConfirmRequest.model_validate_json(body) if body.strip() else ConfirmRequest()
        except ValueError:
            raise HTTPException(status_code=422, detail="Malformed confirmation.") from None
        try:
            view = await run_in_threadpool(get_service().confirm, execution_id, confirmation)
        except ExecutionError as error:
            return fail(request, error, execution_id)
        if form:
            return RedirectResponse(f"/executions/{execution_id}", status_code=303)
        return view

    @router.post("/executions/{execution_id}/cancel")
    async def cancel_execution(request: Request, execution_id: str):
        _check_origin(request)
        try:
            view = await run_in_threadpool(get_service().cancel, execution_id)
        except ExecutionError as error:
            return fail(request, error)
        if _is_form(request):
            return RedirectResponse(f"/executions/{execution_id}", status_code=303)
        return view

    return router
