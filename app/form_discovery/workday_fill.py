"""Fill approved supported Workday controls in the existing session; never navigate."""

from collections.abc import Callable

from playwright.sync_api import Page
from pydantic import BaseModel

from app.application_execution.approval_gate import VerifiedApproval
from app.application_execution.fill_executor import execute
from app.application_execution.fill_planner import PlannedOperation, plan_operations
from app.application_execution.locator_resolver import ResolvedTarget, has_existing_value, resolve_target
from app.application_execution.page_verifier import compare_structure
from app.application_execution.readback_verifier import verify
from app.form_discovery.current_page import CurrentPageReport
from app.form_discovery.models import DiscoveredField
from app.form_discovery.workday_widgets import WIDGET_TYPES, execute_widget, resolve_widget, verify_widget, widget_has_value
from app.application_execution.resume_resolver import ResumeFile, ResumeProblem

TEXT_CONTROLS = frozenset({"text", "email", "tel", "url", "textarea"})


class WorkdayFieldResult(BaseModel):
    label: str | None
    status: str
    reason: str


class WorkdayFillResult(BaseModel):
    status: str
    fields: list[WorkdayFieldResult]
    manual_count: int


def fill_text_fields(page: Page, approved: VerifiedApproval,
                     inspect: Callable[[], CurrentPageReport], expected_binding: str,
                     binding_for: Callable[[CurrentPageReport], str],
                     still_current: Callable[[], bool],
                     resumes: dict[str, ResumeFile | ResumeProblem] | None = None) -> WorkdayFillResult:
    """Recheck structure before each write and read back twice. No retries or values in results."""
    result = WorkdayFillResult(status="stopped", fields=[
        WorkdayFieldResult(label=entry.field_label, status="not_attempted", reason="stopped")
        for entry in approved.entries()], manual_count=len([
            entry for entry in approved.artifact.not_approved_fields if entry.reason != "informational"]))
    entries = approved.entries()

    def resolve(field: DiscoveredField) -> ResolvedTarget:
        if field.html_type in WIDGET_TYPES:
            return resolve_widget(page, field)
        if field.control_type in TEXT_CONTROLS:
            return resolve_target(page, field)
        return ResolvedTarget(field=field, problem="unsupported_control")

    def readback(operation: PlannedOperation, target: ResolvedTarget) -> tuple[bool, str]:
        return verify_widget(operation, target) if target.field.html_type in WIDGET_TYPES else verify(operation, target)

    def fresh_pairs() -> dict[str, DiscoveredField]:
        if not still_current():
            raise ValueError("operation_stopped")
        current = inspect()
        if not still_current():
            raise ValueError("operation_stopped")
        if current.provider != "workday" or binding_for(current) != expected_binding:
            raise ValueError("page_changed")
        comparison = compare_structure(approved.report, current.report, [e.field_id for e in entries])
        if not comparison.ok:
            raise ValueError("page_changed")
        return comparison.pairs

    filled: list[tuple[PlannedOperation, int]] = []

    def stopped() -> WorkdayFillResult:
        for row in result.fields:
            if row.status == "filled_verified":
                row.status, row.reason = "verification_incomplete", "operation_stopped"
        result.manual_count += len(result.fields)
        return result

    try:
        pairs = fresh_pairs()
        targets = {e.field_id: resolve(pairs[e.field_id]) for e in entries}
        plan = plan_operations(approved, targets, resumes or {})
        skips = {item.field_id: item for item in plan.skipped}
        operations = {item.field_id: item for item in plan.operations}
        for index, entry in enumerate(entries):
            row = result.fields[index]
            if entry.field_id not in operations:
                skipped = skips[entry.field_id]
                row.status, row.reason = skipped.status, skipped.reason
                continue
            pairs = fresh_pairs()
            target = resolve(pairs[entry.field_id])
            existing = widget_has_value if target.field.html_type in WIDGET_TYPES else has_existing_value
            if target.problem or target.preexisting or existing(target):
                row.status, row.reason = "skipped", target.problem or "preexisting_value"
                continue
            operation = operations[entry.field_id]
            if not still_current():
                return stopped()
            row.status, row.reason = "failed", "fill_error"
            if target.field.html_type in WIDGET_TYPES:
                def before_write() -> bool:
                    fresh_pairs()
                    return still_current()
                execute_widget(page, operation, target, before_write)
            else:
                execute(operation, target)
            ok, reason = readback(operation, target)
            if not ok:
                row.status, row.reason = "mismatch", reason
                return stopped()
            row.status, row.reason = "filled_verified", "verified"
            filled.append((operation, index))
        pairs = fresh_pairs()
        for operation, index in filled:
            target = resolve(pairs[operation.field_id])
            ok, reason = readback(operation, target)
            if target.problem or not ok:
                result.fields[index].status = "mismatch"
                result.fields[index].reason = target.problem or reason
                return stopped()
        result.status = "verified" if len(filled) == len(entries) else "partial"
    except Exception:
        # The page may contain private values; browser exceptions never leave this boundary.
        result.status = "stopped"
    if result.status == "stopped":
        return stopped()
    result.manual_count += sum(row.status != "filled_verified" for row in result.fields)
    return result
