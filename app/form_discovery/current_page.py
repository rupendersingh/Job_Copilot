"""Read-only provider adapter for an already-open, user-controlled page."""

from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from playwright.sync_api import Page
from pydantic import Field, field_validator

from app.form_discovery.builder import build_report, failed_report, new_discovery_id
from app.form_discovery.dom_scan import PRE_SCAN_WAIT_MS, _SCAN_SCRIPT, scan_page
from app.form_discovery.models import DiscoveryReport, DiscoverySummary, RawPageScan, _Strict


def provider_for_url(url: str) -> Literal["greenhouse", "workday", "unknown"]:
    host = (urlsplit(url).hostname or "").lower()
    for suffix, provider in (("greenhouse.io", "greenhouse"), ("myworkdayjobs.com", "workday")):
        if host == suffix or host.endswith("." + suffix):
            return provider
    return "unknown"


def safe_url(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


class DiscoveryBrowserRequest(_Strict):
    application_url: str = Field(min_length=1, max_length=2048)

    @field_validator("application_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or parsed.username or parsed.password
                or parsed.port not in {None, 443} or provider_for_url(value) == "unknown"):
            raise ValueError("Use an HTTPS greenhouse.io or myworkdayjobs.com posting URL without credentials.")
        return value


class CurrentPageReport(_Strict):
    """Transient provider envelope with an optional observed wizard-step marker."""

    provider: Literal["greenhouse", "workday", "unknown"]
    report: DiscoveryReport
    page_key: str | None = None


def scan_workday_page(page: Page, wait_ms: int = PRE_SCAN_WAIT_MS) -> RawPageScan:
    """No widget interaction, option opening, values, title or answer summary."""
    page.wait_for_load_state("load")
    if wait_ms:
        page.wait_for_timeout(max(0, min(wait_ms, PRE_SCAN_WAIT_MS)))
    scan = RawPageScan.model_validate(page.evaluate(_SCAN_SCRIPT, True))
    scan.final_url = safe_url(scan.final_url)
    return scan


def inspect_current_page(page: Page, opened_url: str, wait_ms: int = PRE_SCAN_WAIT_MS) -> CurrentPageReport:
    """Inspect the original page only. Never navigate, select another tab or retry."""
    discovery_id = new_discovery_id()
    requested_url = safe_url(opened_url)
    provider = provider_for_url(page.url)
    if provider == "unknown":
        return CurrentPageReport(provider=provider, report=failed_report(
            discovery_id=discovery_id, requested_url=requested_url, code="inspection_failed",
            message="Current page provider is unsupported. Return manually to the application page."))
    scan = scan_workday_page(page, wait_ms) if provider == "workday" else scan_page(page, wait_ms)
    # Keep the opened host as the identity anchor, even after manual sign-in redirects.
    report = build_report(scan, discovery_id=discovery_id, requested_url=requested_url)
    page_key = None
    if provider == "workday" and report.discovery_status not in {"blocked", "failed"}:
        # Only fixed, observed markers. Never read progress captions or summary answers.
        keys = page.evaluate("""() => ['applyFlowMyInfoPage', 'applyFlowMyExpPage',
          'applyFlowPrimaryQuestionsPage', 'applyFlowVoluntaryDisclosuresPage'].filter(key =>
          [...document.querySelectorAll('[data-automation-id="' + key + '"]')]
          .some(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden'))""")
        if len(keys) == 1:
            page_key = keys[0]
        if page_key == "applyFlowMyExpPage":
            for field in report.fields:
                if field.discovery_status != "informational" and field.html_type != "workday-resume":
                    field.discovery_status = "unsupported"
            report.summary = DiscoverySummary(**{
                key: sum(field.discovery_status == key for field in report.fields)
                for key in DiscoverySummary.model_fields})
    return CurrentPageReport(provider=provider, report=report, page_key=page_key)
