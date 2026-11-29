"""Plain-form UI for Milestone 13. Reports are returned, never stored."""

from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.form_discovery.browser_service import DiscoveryBrowserError, DiscoveryBrowserService
from app.form_discovery.current_page import CurrentPageReport, DiscoveryBrowserRequest
from app.form_discovery.service import DiscoveryInProgressError
from app.mapping_review.routes import _check_origin
from app.mapping_review.service import MappingReviewService, ReviewError
from app.field_mapping.service import MappingProfileInvalidError, MappingProfileNotFoundError

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


def build_router(get_service: Callable[[], DiscoveryBrowserService],
                 get_reviews: Callable[[], MappingReviewService] | None = None) -> APIRouter:
    router = APIRouter()

    def render(request: Request, *, result: CurrentPageReport | None = None,
               message: str | None = None, status: int = 200, fill_result=None, upload_preview=None) -> HTMLResponse:
        response = TEMPLATES.TemplateResponse(request=request, name="form_discovery/current.html",
                                             context={"result": result, "message": message,
                                                      "fill_result": fill_result, "upload_preview": upload_preview,
                                                      "workday_run_id": get_service().run_id,
                                                      "tracking_error": get_service().tracking_error}, status_code=status)
        response.headers["Cache-Control"] = "no-store"
        return response

    @router.get("/discovery-browser")
    def view(request: Request) -> HTMLResponse:
        return render(request)

    @router.post("/discovery-browser/open")
    async def open_browser(request: Request) -> HTMLResponse:
        body = await request.body()
        if len(body) > 8192:
            return render(request, message="Posting URL is too long.", status=422)
        try:
            url = parse_qs(body.decode("utf-8")).get("application_url", [""])[0]
            validated = DiscoveryBrowserRequest(application_url=url)
        except (ValidationError, ValueError):
            return render(request, message="Enter an HTTPS greenhouse.io or myworkdayjobs.com posting URL without credentials.", status=422)
        # Sync browser work belongs off the ASGI event-loop thread.
        try:
            await run_in_threadpool(get_service().launch, validated.application_url)
            return render(request, message="Browser opened. Sign in and navigate manually, then scan when the application page is ready.")
        except (DiscoveryBrowserError, DiscoveryInProgressError) as error:
            return render(request, message=str(error), status=409)

    @router.post("/discovery-browser/scan")
    def scan(request: Request) -> HTMLResponse:
        try:
            return render(request, result=get_service().scan())
        except (DiscoveryBrowserError, DiscoveryInProgressError) as error:
            return render(request, message=str(error), status=409)

    @router.post("/discovery-browser/close")
    def close(request: Request) -> HTMLResponse:
        try:
            get_service().close()
            return render(request, message="Discovery browser closed. Sign-in state has been discarded.")
        except DiscoveryInProgressError as error:
            return render(request, message=str(error), status=409)

    @router.post("/discovery-browser/review")
    def review(request: Request):
        _check_origin(request)
        if get_reviews is None:
            return render(request, message="Workday review is unavailable.", status=409)
        try:
            view = get_service().start_review(get_reviews())
        except (DiscoveryBrowserError, DiscoveryInProgressError, ReviewError,
                MappingProfileInvalidError, MappingProfileNotFoundError) as error:
            return render(request, message=str(error), status=409)
        return RedirectResponse(f"/reviews/{view.review_id}", status_code=303,
                                headers={"Cache-Control": "no-store"})

    @router.post("/discovery-browser/upload-preview")
    async def upload_preview(request: Request):
        _check_origin(request)
        body = await request.body()
        try:
            fields = parse_qs(body.decode("utf-8")) if len(body) <= 1024 else {}
        except UnicodeError:
            fields = {}
        if get_reviews is None or set(fields) != {"review_id"} or len(fields["review_id"]) != 1:
            return render(request, message="Invalid upload preview request.", status=422)
        try:
            preview = await run_in_threadpool(get_service().preview_resume, get_reviews(), fields["review_id"][0])
            return render(request, upload_preview=preview)
        except (DiscoveryBrowserError, DiscoveryInProgressError, ReviewError) as error:
            return render(request, message=str(error), status=409)

    @router.post("/discovery-browser/fill")
    async def fill(request: Request):
        _check_origin(request)
        body = await request.body()
        if len(body) > 1024:
            return render(request, message="Invalid fill request.", status=422)
        try:
            fields = parse_qs(body.decode("utf-8"))
        except UnicodeError:
            return render(request, message="Invalid fill request.", status=422)
        review_ids = fields.get("review_id", [])
        if (set(fields) - {"review_id", "confirm_fill", "confirm_upload"}
                or fields.get("confirm_upload", ["no"]) not in (["yes"], ["no"])):
            return render(request, message="Invalid fill request.", status=422)
        if get_reviews is None or len(review_ids) != 1 or fields.get("confirm_fill") != ["yes"]:
            return render(request, message="Confirm filling the approved fields first.", status=422)
        try:
            result = await run_in_threadpool(get_service().fill_review, get_reviews(), review_ids[0],
                                            fields.get("confirm_upload") == ["yes"])
        except (DiscoveryBrowserError, DiscoveryInProgressError, ReviewError) as error:
            return render(request, message=str(error), status=409)
        return render(request, fill_result=result)

    return router
