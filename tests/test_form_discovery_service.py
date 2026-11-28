"""Milestone 5 service-level tests: transience, error reports, cleanup, one-at-a-time.

These tests start their own browser sessions, so they live apart from the
module-scoped shared session in ``test_form_discovery.py`` (Playwright's sync
API allows only one running instance per thread).
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

import pytest

from app.browser.browser_session import BrowserSession
from app.form_discovery.__main__ import main as cli_main
from app.form_discovery.service import DiscoveryInProgressError, FormDiscoveryService

FIXTURE = Path(__file__).parent / "fixtures" / "form_discovery" / "application_form.html"


def data_url(html: str) -> str:
    return "data:text/html;charset=utf-8," + quote(html)


class TrackingSession(BrowserSession):
    instances: list[TrackingSession] = []

    def __init__(self) -> None:
        super().__init__()
        self.closed = False
        TrackingSession.instances.append(self)

    def close(self) -> None:
        super().close()
        self.closed = True


def test_discovery_results_are_transient(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    TrackingSession.instances.clear()
    service = FormDiscoveryService(session_factory=TrackingSession)

    report = service.discover(data_url(FIXTURE.read_text(encoding="utf-8")))

    assert report.discovery_status == "partial"
    assert len(report.fields) == 13
    assert list(tmp_path.iterdir()) == []  # no files, databases or screenshots written
    assert set(vars(service)) == {"_session_factory", "_scanner", "_lock"}  # no retained results
    assert TrackingSession.instances[0].closed


def test_navigation_failure_returns_failed_report_and_releases_browser() -> None:
    TrackingSession.instances.clear()
    report = FormDiscoveryService(session_factory=TrackingSession).discover("not a valid url")

    assert report.discovery_status == "failed"
    assert [issue.code for issue in report.issues] == ["navigation_failed"]
    assert report.fields == []
    assert TrackingSession.instances[0].closed


def test_inspection_failure_returns_failed_report_and_releases_browser() -> None:
    TrackingSession.instances.clear()

    def broken_scanner(page):
        raise ValueError("unexpected DOM")

    report = FormDiscoveryService(session_factory=TrackingSession, scanner=broken_scanner).discover(data_url("<p>x</p>"))

    assert report.discovery_status == "failed"
    assert [issue.code for issue in report.issues] == ["inspection_failed"]
    assert TrackingSession.instances[0].closed


def test_only_one_discovery_runs_at_a_time() -> None:
    service = FormDiscoveryService()
    service._lock.acquire()
    try:
        with pytest.raises(DiscoveryInProgressError):
            service.discover(data_url("<p>x</p>"))
    finally:
        service._lock.release()


def test_cli_rejects_non_greenhouse_url(capsys) -> None:
    assert cli_main(["https://jobs.lever.co/example/1"]) == 2
    assert "greenhouse.io" in capsys.readouterr().err
