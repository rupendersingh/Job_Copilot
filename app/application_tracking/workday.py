"""Value-free Workday run history; never drives a browser or establishes submission."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PageKey = Literal["applyFlowMyInfoPage", "applyFlowMyExpPage", "applyFlowPrimaryQuestionsPage",
                  "applyFlowVoluntaryDisclosuresPage"]
EventState = Literal["opened", "inspection_ready", "inspection_blocked", "inspection_failed",
                     "review_ready", "fill_started", "fill_verified", "fill_stopped",
                     "fill_uncertain", "fill_refused", "closed", "session_lost", "interrupted"]


class WorkdayEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: EventState
    page_key: PageKey | None = None
    review_id: str | None = None
    verified_count: int = Field(default=0, ge=0)
    manual_count: int = Field(default=0, ge=0)
