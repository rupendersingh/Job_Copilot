"""Local Workday history and explicitly user-reported outcomes."""

from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.application_tracking.repository import WorkdayTracking
from app.mapping_review.routes import _check_origin

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


def build_router(get_tracking: Callable[[], WorkdayTracking], get_error: Callable[[], str | None]):
    router = APIRouter()

    def render(request, *, runs=None, run=None, events=None, error=None, status=200):
        response = TEMPLATES.TemplateResponse(request=request, name="application_tracking/workday.html",
            context={"runs": runs, "run": run, "events": events, "error": error or get_error()},
            status_code=status)
        response.headers["Cache-Control"] = "no-store"
        return response

    @router.get("/workday-applications")
    def history(request: Request):
        try:
            return render(request, runs=get_tracking().history())
        except Exception:
            return render(request, error="Workday history is unavailable.", status=503)

    @router.get("/workday-applications/{run_id}")
    def detail(request: Request, run_id: str):
        try:
            run, events = get_tracking().detail(run_id)
            return render(request, run=run, events=events)
        except KeyError:
            return render(request, error="Workday run was not found.", status=404)
        except Exception:
            return render(request, error="Workday history is unavailable.", status=503)

    @router.post("/workday-applications/{run_id}/report")
    async def report(request: Request, run_id: str):
        _check_origin(request)
        body = await request.body()
        try:
            fields = parse_qs(body.decode("utf-8")) if len(body) <= 1024 else {}
        except UnicodeError:
            fields = {}
        if (set(fields) != {"status"} or len(fields["status"]) != 1 or fields["status"][0] not in
                {"not_reported", "reported_submitted", "reported_not_submitted"}):
            return render(request, error="Choose a valid submission report.", status=422)
        try:
            get_tracking().report(run_id, fields["status"][0])
        except KeyError:
            return render(request, error="Workday run was not found.", status=404)
        except Exception:
            return render(request, error="Your report could not be saved.", status=503)
        return RedirectResponse(f"/workday-applications/{run_id}", status_code=303,
                                headers={"Cache-Control": "no-store"})

    return router
