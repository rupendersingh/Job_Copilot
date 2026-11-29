"""Local FastAPI entry point for JobCopilot."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request

from app.form_discovery.models import DiscoveryReport, DiscoveryRequest
from app.form_discovery.service import DiscoveryInProgressError, FormDiscoveryService
from app.form_discovery.browser_service import DiscoveryBrowserService
from app.form_discovery.routes import build_router as build_discovery_router
from app.job_intelligence.models import JobLoadRequest, JobRecord
from app.job_intelligence.page_reader import JobPageReadError, JobPageReader
from app.job_intelligence.parser import JobParser
from app.job_intelligence.repository import JobRepository

from app.field_mapping.models import MappingReport
from app.field_mapping.service import (
    FieldMappingService,
    MappingProfileInvalidError,
    MappingProfileNotFoundError,
)

from fastapi.staticfiles import StaticFiles

from app.mapping_review.routes import build_router
from app.mapping_review.service import MappingReviewService

import atexit
from contextlib import asynccontextmanager

from app.application_execution.routes import build_router as build_execution_router
from app.application_execution.service import ApplicationExecutionService
from app.application_submission.repository import SubmissionRepository
from app.application_submission.routes import build_router as build_submission_router
from app.application_submission.service import ApplicationSubmissionService
from app.application_tracking.repository import TrackingRepository
from app.application_tracking.routes import build_router as build_tracking_router
from app.application_tracking.service import ApplicationTrackingService
from app.application_tracking.repository import WorkdayTracking
from app.application_tracking.workday_routes import build_router as build_workday_tracking_router
from app.browser.browser_session import BrowserSession
from app.candidate_profile.service import ProfileService



@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Explicit startup: prepare the submission table and recover interrupted attempts (database only).

    No browser is launched and nothing is submitted here. Importing this module has no database side effect
    for the submission store; it is initialized only when the application actually starts.
    """
    submission_repository.initialize()
    tracking_repository.initialize()  # Milestone 10: schema, then in-flight runs become ``interrupted``
    workday_tracking.initialize()
    try:
        yield
    finally:
        discovery_browser_service.close()


app = FastAPI(title="JobCopilot", lifespan=lifespan)


@app.middleware("http")
async def private_review_responses(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/reviews" or request.url.path.startswith("/reviews/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.mount("/static", StaticFiles(directory=str(Path(__file__).resolve().parent / "static")), name="static")
job_page_reader = JobPageReader()
job_parser = JobParser()
job_repository = JobRepository(Path("data") / "jobcopilot.sqlite3")
form_discovery_service = FormDiscoveryService()
workday_tracking = WorkdayTracking(Path("data") / "jobcopilot.sqlite3")
discovery_browser_service = DiscoveryBrowserService(tracking=workday_tracking)
app.include_router(build_workday_tracking_router(lambda: workday_tracking,
                                               lambda: discovery_browser_service.tracking_error))
atexit.register(lambda: discovery_browser_service.close())
app.include_router(build_discovery_router(lambda: discovery_browser_service, lambda: mapping_review_service))
field_mapping_service = FieldMappingService(Path("candidate_data") / "profile.yaml")
# Transient review/approval state lives in this object's memory only (Milestone 7).
mapping_review_service = MappingReviewService(Path("candidate_data") / "profile.yaml")
# The lambda reads the module global at call time, so tests can swap the service.
app.include_router(build_router(lambda: mapping_review_service))
# Controlled filling (Milestone 8). Headed so the user can supervise and inspect the form; it never
# submits. One operation at a time; all state is transient. The browser is released at process exit.
# Local application history (Milestone 10): runs and state transitions persist in the same SQLite file. The
# tracker is only notified by the execution and submission services; it never drives them. The lambdas read
# the module global at call time, so tests can swap the tracking service.
tracking_repository = TrackingRepository(Path("data") / "jobcopilot.sqlite3")
application_execution_service = ApplicationExecutionService(
    lambda: mapping_review_service,
    lambda: ProfileService().load(Path("candidate_data") / "profile.yaml"),
    session_factory=lambda: BrowserSession(headless=False),
    tracker=lambda: application_tracking_service,
)
atexit.register(lambda: application_execution_service.shutdown())
app.include_router(build_execution_router(lambda: application_execution_service, lambda: mapping_review_service))
# Controlled submission (Milestone 9): one native click after explicit final confirmation, never at startup or
# in the background. Outcomes (no form values) persist in the same SQLite file as job records.
submission_repository = SubmissionRepository(Path("data") / "jobcopilot.sqlite3")
application_submission_service = ApplicationSubmissionService(
    application_execution_service, lambda: mapping_review_service, submission_repository,
    tracker=lambda: application_tracking_service)
atexit.register(lambda: application_submission_service.shutdown())
app.include_router(build_submission_router(lambda: application_submission_service))
application_tracking_service = ApplicationTrackingService(
    tracking_repository, submissions=submission_repository,
    job_lookup=lambda url: job_repository.find_by_application_url(url),
    browser_probe=lambda execution_id: application_execution_service.browser_open(execution_id))
app.include_router(build_tracking_router(lambda: application_tracking_service))


@app.get("/health")
def health() -> dict[str, str]:
    """Return the local service health status."""
    return {"status": "ok"}


@app.post("/jobs", response_model=JobRecord, status_code=201)
def load_job(request: JobLoadRequest) -> JobRecord:
    """Load, normalize, and store one user-supplied job URL."""
    try:
        html = job_page_reader.read(request.source_url)
    except JobPageReadError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return job_repository.save(job_parser.extract(request.source_url, html))


@app.get("/jobs/{job_id}", response_model=JobRecord)
def get_job(job_id: str) -> JobRecord:
    """Retrieve one locally persisted job record."""
    record = job_repository.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job record not found.")
    return record


@app.post("/form-discoveries", response_model=DiscoveryReport)
def discover_form(request: DiscoveryRequest) -> DiscoveryReport:
    """Run one transient, read-only discovery of a Greenhouse application form.

    The report is returned and not stored; there is no retrieval endpoint.
    """
    try:
        return form_discovery_service.discover(request.application_url)
    except DiscoveryInProgressError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.post("/field-mappings", response_model=MappingReport)
def map_fields_endpoint(report: DiscoveryReport) -> MappingReport:
    """Propose field mappings for a discovery report against the local candidate profile.

    Proposals only: nothing is filled, approved, or stored, and there is no
    retrieval endpoint. The profile is read, never modified.
    """
    try:
        return field_mapping_service.map(report)
    except MappingProfileNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except MappingProfileInvalidError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
