"""Narrow Workday widget adapter; no navigation or arbitrary button targets."""

from collections.abc import Callable
from datetime import date
import re

from playwright.sync_api import Locator, Page, expect

from app.application_execution.fill_planner import PlannedOperation
from app.application_execution.locator_resolver import ResolvedTarget
from app.application_execution.resume_resolver import still_unchanged
from app.form_discovery.models import DiscoveredField

WIDGET_TYPES = frozenset({"workday-phone-type", "workday-full-date", "workday-resume"})
PHONE_SELECTOR = ('[data-automation-id="applyFlowMyInfoPage"] '
                  'button[type="button"][id="phoneNumber--phoneType"][name="phoneType"][aria-haspopup="listbox"]')
RESUME_WRAPPER = '[data-automation-id="applyFlowMyExpPage"] [data-automation-id="attachments-FileUpload"]'
DATE_PARTS = tuple(f'input[role="spinbutton"][data-automation-id="dateSection{part}-input"]'
                   for part in ("Month", "Day", "Year"))


def _one(locator: Locator, *, visible: bool = True) -> Locator:
    if locator.count() != 1 or (visible and not locator.is_visible()) or not locator.is_enabled():
        raise ValueError("widget_not_unique_or_enabled")
    return locator


def resolve_widget(page: Page, field: DiscoveredField) -> ResolvedTarget:
    """Require the exact recognized shape; hidden file input is scoped to its visible picker."""
    try:
        if field.html_type == "workday-phone-type" and field.element_id == "phoneNumber--phoneType":
            locator = _one(page.locator(PHONE_SELECTOR))
        elif field.html_type == "workday-full-date":
            if not re.fullmatch(r"[A-Za-z0-9_:.\-]{1,200}", field.element_id or ""):
                raise ValueError("date_id_unsupported")
            locator = _one(page.locator(
                '[data-automation-id="applyFlowPrimaryQuestionsPage"], '
                '[data-automation-id="applyFlowVoluntaryDisclosuresPage"]')
                .locator(f'[data-automation-id="dateInputWrapper"][role="group"][id="{field.element_id}"]'))
            if locator.locator("input").count() != 3:
                raise ValueError("date_structure_changed")
            for selector in DATE_PARTS:
                part = _one(locator.locator(selector))
                if part.get_attribute("readonly") is not None:
                    raise ValueError("date_not_editable")
        elif field.html_type == "workday-resume":
            wrapper = _one(page.locator(RESUME_WRAPPER))
            _one(wrapper.locator('button[type="button"][id="resumeAttachments--attachments"][data-automation-id="select-files"]'))
            locator = _one(wrapper.locator('input[type="file"][data-automation-id="file-upload-input-ref"]'), visible=False)
            if wrapper.locator('input[type="file"]').count() != 1:
                raise ValueError("upload_not_unique")
        else:
            raise ValueError("unsupported_widget")
        target = ResolvedTarget(field=field, locator=locator)
        target.preexisting = widget_has_value(target)
        return target
    except Exception:
        return ResolvedTarget(field=field, problem="widget_structure_unsupported")


def widget_has_value(target: ResolvedTarget) -> bool:
    """Unknown or partially populated state is never replaced."""
    try:
        locator = target.locator
        if locator is None:
            return True
        if target.field.html_type == "workday-phone-type":
            return " ".join(locator.inner_text().split()) != "Select One"
        if target.field.html_type == "workday-full-date":
            return any(locator.locator(selector).input_value().strip() for selector in DATE_PARTS)
        if target.field.html_type == "workday-resume":
            wrapper = locator.locator('xpath=ancestor::*[@data-automation-id="attachments-FileUpload"]')
            # Attachment text or a removal control means an existing attachment,
            # even if Workday has cleared the native file input.
            return bool(locator.input_value() or wrapper.locator('[data-automation-id="file-upload-item"], [data-automation-id*="fileName"], '
                '[data-automation-id*="filename"], [data-automation-id*="delete"], '
                '[data-automation-id*="remove"]').count()
                or wrapper.locator('button:not([data-automation-id="select-files"])').count()
                or re.search(r"\.(?:pdf|docx?|rtf|txt)(?:\s|$)", wrapper.inner_text(), re.I))
    except Exception:
        return True
    return True


def _phone_menu(page: Page, button: Locator) -> Locator:
    controlled_id = button.get_attribute("aria-controls")
    if button.get_attribute("aria-expanded") != "true" or not controlled_id:
        raise ValueError("menu_not_linked")
    menus = [menu for menu in page.get_by_role("listbox").all()
             if menu.get_attribute("id") == controlled_id and menu.is_visible()]
    if len(menus) != 1:
        raise ValueError("menu_not_unique")
    return menus[0]


def choose_phone_type(page: Page, target: ResolvedTarget, value: str,
                      before_write: Callable[[], bool]) -> None:
    """Only the verified phone-type button and its linked option may be clicked."""
    button = _one(page.locator(PHONE_SELECTOR))
    if not before_write() or widget_has_value(target):
        raise ValueError("operation_stopped")
    if button.get_attribute("aria-expanded") != "true":
        button.click(timeout=5000)
    menu = _phone_menu(page, button)
    enabled = [option for option in menu.get_by_role("option").all()
               if option.is_visible() and option.is_enabled() and option.get_attribute("aria-disabled") != "true"]
    labels = [" ".join(option.inner_text().split()) for option in enabled]
    if labels != [option.label for option in target.field.options] or labels.count(value) != 1:
        raise ValueError("options_changed")
    option = enabled[labels.index(value)]
    # Opening a menu can trigger page changes. Inspect again before selection.
    if not before_write() or widget_has_value(target):
        raise ValueError("operation_stopped")
    option.click(timeout=5000)
    expect(button).not_to_have_attribute("aria-expanded", "true", timeout=5000)
    expect(menu).to_be_hidden(timeout=5000)


def execute_widget(page: Page, operation: PlannedOperation, target: ResolvedTarget,
                   before_write: Callable[[], bool]) -> None:
    if target.locator is None or not before_write() or widget_has_value(target):
        raise ValueError("operation_stopped")
    if target.field.html_type == "workday-phone-type":
        choose_phone_type(page, target, operation.value, before_write)
    elif target.field.html_type == "workday-full-date":
        checked = date.fromisoformat(operation.value)
        for selector, value in zip(DATE_PARTS, (checked.month, checked.day, checked.year)):
            part = _one(target.locator.locator(selector))
            if not before_write() or part.input_value().strip():
                raise ValueError("operation_stopped")
            part.fill(str(value), timeout=5000)
    elif target.field.html_type == "workday-resume":
        if (operation.resume is None or not still_unchanged(operation.resume)
                or not before_write() or widget_has_value(target)):
            raise ValueError("resume_changed")
        target.locator.set_input_files(str(operation.resume.path), timeout=5000)
    else:
        raise ValueError("unsupported_widget")


def verify_widget(operation: PlannedOperation, target: ResolvedTarget) -> tuple[bool, str]:
    try:
        locator = target.locator
        if locator is None:
            return False, "readback_mismatch"
        container = locator.locator('xpath=ancestor::*[starts-with(@data-automation-id,"formField-")][1]')
        errors = '[aria-invalid="true"], [data-automation-id="errorMessage"]:visible, [role="alert"]:visible'
        if (locator.get_attribute("aria-invalid") == "true" or locator.locator(errors).count()
                or (container.count() == 1 and container.locator(errors).count())):
            return False, "portal_validation_error"
        if target.field.html_type == "workday-phone-type":
            return (locator.get_attribute("aria-expanded") != "true" and
                    " ".join(locator.inner_text().split()) == operation.value), "readback_mismatch"
        if target.field.html_type == "workday-full-date":
            parts = [locator.locator(selector).input_value().strip() for selector in DATE_PARTS]
            if not all(re.fullmatch(r"[0-9]+", part) for part in parts):
                return False, "readback_mismatch"
            month, day, year = map(int, parts)
            return date(year, month, day).isoformat() == operation.value, "readback_mismatch"
        if target.field.html_type == "workday-resume" and operation.resume is not None:
            wrapper = locator.locator('xpath=ancestor::*[@data-automation-id="attachments-FileUpload"]')
            # Native chooser state alone does not prove Workday accepted the file.
            items = wrapper.locator('[data-automation-id="file-upload-item"]')
            if items.count() > 1:
                return False, "readback_mismatch"
            expect(items).to_have_count(1, timeout=5000)
            shown = items.locator('[data-automation-id="file-upload-item-name"]')
            success = items.locator('[data-automation-id="file-upload-successful"]')
            expect(shown).to_have_text(operation.resume.filename, timeout=5000)
            expect(success).to_be_visible(timeout=5000)
            return (shown.count() == 1 and shown.inner_text().strip() == operation.resume.filename
                    and success.count() == 1 and not wrapper.locator('[role="alert"]').count()
                    and still_unchanged(operation.resume)), "readback_mismatch"
    except Exception:
        return False, "readback_mismatch"
    return False, "readback_mismatch"
