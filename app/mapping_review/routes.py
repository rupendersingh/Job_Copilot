"""HTTP routes for the review screen and the review JSON API.

Every route serves JSON to API clients and HTML to browsers (Accept: text/html,
or a form post). Decisions are validated server-side by ``MappingReviewService``;
nothing a client sends is trusted as a status or approval.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.field_mapping.service import MappingProfileInvalidError, MappingProfileNotFoundError
from app.form_discovery.models import DiscoveryReport
from app.mapping_review.models import ApprovalArtifact, DecisionRequest, ReviewView, VerificationResult
from app.mapping_review.service import (
    ApprovalVerificationError,
    DecisionConflictError,
    DecisionInvalidError,
    DecisionNotAllowedError,
    FieldNotFoundError,
    MappingReviewService,
    ReviewError,
    ReviewExpiredError,
    ReviewIncompleteError,
    ReviewInvalidatedError,
    ReviewNotFoundError,
    ReviewSealedError,
    ReviewStartError,
)

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
MAX_BODY_BYTES = 2_000_000

_STATUS: dict[type[Exception], int] = {
    ReviewStartError: 422,
    DecisionInvalidError: 422,
    ReviewNotFoundError: 404,
    FieldNotFoundError: 404,
    MappingProfileNotFoundError: 404,
    ReviewExpiredError: 410,
    ReviewInvalidatedError: 409,
    ReviewSealedError: 409,
    DecisionNotAllowedError: 409,
    DecisionConflictError: 409,
    ReviewIncompleteError: 409,
    MappingProfileInvalidError: 409,
}
_VERIFY_STATUS = {"token_invalid": 403, "unknown_review": 404, "expired": 410, "not_complete": 409, "invalidated": 409}
_GROUP_TITLES = [
    ("proposed", "Proposed mappings - awaiting your decision",
     "A candidate-profile value is proposed. Nothing is approved until you approve or correct it."),
    ("approved", "Approved mappings", "Approved as proposed, or corrected by you for this application only."),
    ("rejected", "Rejected mappings", "You rejected the proposed value. Nothing will be filled."),
    ("manual_required", "Manual handling required",
     "No safe proposed value, or you chose manual handling. Answer these yourself in the form."),
    ("unmapped", "Unmapped fields", "No rule maps this field to your profile. Answer it yourself in the form."),
    ("unsupported", "Unsupported controls",
     "Comboboxes, date-year inputs and other unsupported controls stay manual. Approval cannot change that."),
    ("restricted", "Restricted fields",
     "Fields restricted by the current safety rules cannot be mapped or approved. Credentials always stay restricted."),
    ("informational", "Informational (not questions)", "Hidden inputs, buttons and CAPTCHA response fields."),
]


def _status_for(error: Exception) -> int:
    for error_type, code in _STATUS.items():
        if isinstance(error, error_type):
            return code
    return 400


def _wants_html(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


def _is_form(request: Request) -> bool:
    return request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded")


def _check_origin(request: Request) -> None:
    """Refuse a cross-site browser POST. Requests without an Origin header (API clients) pass."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    if urlparse(origin).netloc != request.headers.get("host", ""):
        raise HTTPException(status_code=403, detail="Cross-origin requests are not accepted.")


async def _body(request: Request) -> bytes:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Request body too large.")
    return body


async def _form(request: Request) -> dict[str, str]:
    parsed = parse_qs((await _body(request)).decode("utf-8", "replace"), keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def _validation_detail(error: ValidationError) -> list[dict[str, str]]:
    # Locations and messages only; never the submitted input.
    return [{"loc": ".".join(str(part) for part in item["loc"]), "msg": item["msg"]} for item in error.errors()]


def build_router(get_service: Callable[[], MappingReviewService]) -> APIRouter:
    """Build the router. ``get_service`` is resolved per request so tests can swap the service."""
    router = APIRouter()

    def render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
        return TEMPLATES.TemplateResponse(request, name, context, status_code=status_code)

    def review_page(request: Request, view: ReviewView, *, error: str | None = None, notice: str | None = None,
                    status_code: int = 200) -> HTMLResponse:
        groups = [
            {"key": key, "title": title, "help": help_text, "fields": [f for f in view.fields if f.group == key]}
            for key, title, help_text in _GROUP_TITLES
        ]
        return render(request, "mapping_review/review.html",
                      {"view": view, "groups": groups, "error": error, "notice": notice}, status_code)

    def error_page(request: Request, error: Exception, status_code: int) -> HTMLResponse:
        return render(request, "mapping_review/error.html", {"message": str(error), "status": status_code}, status_code)

    def fail(request: Request, error: ReviewError | MappingProfileNotFoundError | MappingProfileInvalidError,
             review_id: str | None = None):
        """JSON clients get an HTTP error; browsers get the page with the reason shown."""
        status_code = _status_for(error)
        if not _wants_html(request) and not _is_form(request):
            raise HTTPException(status_code=status_code, detail=str(error)) from error
        if review_id is not None:
            try:
                return review_page(request, get_service().view(review_id), error=str(error), status_code=status_code)
            except ReviewError:
                pass
        return error_page(request, error, status_code)

    @router.get("/reviews/new", response_class=HTMLResponse)
    def new_review_page(request: Request) -> HTMLResponse:
        return render(request, "mapping_review/new.html", {"error": None})

    @router.post("/reviews")
    async def start_review(request: Request):
        _check_origin(request)
        form = _is_form(request)
        body = (await _form(request)).get("discovery_json", "") if form else (await _body(request)).decode("utf-8", "replace")
        try:
            report = DiscoveryReport.model_validate_json(body)
        except ValidationError as error:
            if form:
                return render(request, "mapping_review/new.html",
                              {"error": "That is not a valid discovery report (JSON from POST /form-discoveries)."}, 422)
            raise HTTPException(status_code=422, detail=_validation_detail(error)) from None
        try:
            view = get_service().start(report)
        except (ReviewError, MappingProfileNotFoundError, MappingProfileInvalidError) as error:
            if form:
                return render(request, "mapping_review/new.html", {"error": str(error)}, _status_for(error))
            raise HTTPException(status_code=_status_for(error), detail=str(error)) from error
        if form:
            return RedirectResponse(f"/reviews/{view.review_id}", status_code=303)
        return Response(view.model_dump_json(), status_code=201, media_type="application/json",
                        headers={"Location": f"/reviews/{view.review_id}"})

    @router.get("/reviews/{review_id}")
    def get_review(request: Request, review_id: str):
        try:
            view = get_service().view(review_id)
        except ReviewError as error:
            return fail(request, error)
        if _wants_html(request):
            return review_page(request, view)
        return view

    @router.post("/reviews/{review_id}/fields/{field_id}/decision")
    async def decide(request: Request, review_id: str, field_id: str):
        _check_origin(request)
        form = _is_form(request)
        try:
            if form:
                data = await _form(request)
                decision = DecisionRequest(action=data.get("action", ""), value=data.get("value") or None)  # type: ignore[arg-type]
            else:
                decision = DecisionRequest.model_validate_json(await _body(request))
        except ValidationError as error:
            if form:
                return fail(request, DecisionInvalidError("Unknown or malformed decision."), review_id)
            raise HTTPException(status_code=422, detail=_validation_detail(error)) from None
        try:
            view = get_service().decide(review_id, field_id, decision)
        except ReviewError as error:
            return fail(request, error, review_id)
        if form:
            return RedirectResponse(f"/reviews/{review_id}#field-{field_id}", status_code=303)
        return view

    @router.post("/reviews/{review_id}/complete")
    async def complete_review(request: Request, review_id: str):
        _check_origin(request)
        try:
            artifact = get_service().complete(review_id)
        except ReviewError as error:
            return fail(request, error, review_id)
        if _is_form(request):
            return RedirectResponse(f"/reviews/{review_id}", status_code=303)
        return artifact

    @router.post("/reviews/{review_id}/verify")
    async def verify_review(request: Request, review_id: str):
        """JSON: verify a submitted ApprovalArtifact. Form: verify this review's own artifact."""
        _check_origin(request)
        service = get_service()
        if _is_form(request):
            try:
                view = service.view(review_id)
            except ReviewError as error:
                return fail(request, error)
            if view.approval is None:
                return review_page(request, view, error="The review has not been completed; there is nothing to verify.",
                                   status_code=409)
            try:
                service.verify(view.approval)
            except ApprovalVerificationError as error:
                try:
                    current = service.view(review_id)
                except ReviewError:
                    current = view
                return review_page(request, current, error=f"Approval did not verify: {error.reason}.",
                                   status_code=_VERIFY_STATUS[error.reason])
            return review_page(request, service.view(review_id), notice="Approval verified: signature, expiry, profile, "
                               "rules and mapping all match the state you reviewed.")
        try:
            artifact = ApprovalArtifact.model_validate_json(await _body(request))
        except ValidationError as error:
            raise HTTPException(status_code=422, detail=_validation_detail(error)) from None
        if artifact.review_id != review_id:
            raise HTTPException(status_code=403, detail={"valid": False, "reason": "token_invalid"})
        try:
            return service.verify(artifact)
        except ApprovalVerificationError as error:
            raise HTTPException(status_code=_VERIFY_STATUS[error.reason],
                                detail={"valid": False, "reason": error.reason}) from None

    return router


__all__ = ["VerificationResult", "build_router"]
