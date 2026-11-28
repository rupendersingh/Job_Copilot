from __future__ import annotations

import pytest

from app.browser.browser_session import BrowserNavigationError, BrowserSession


def test_browser_session_captures_title_and_url() -> None:
    test_page = "data:text/html,<title>JobCopilot Smoke Test</title><h1>Ready</h1>"

    with BrowserSession() as session:
        page = session.open_page(test_page)

    assert page.title == "JobCopilot Smoke Test"
    assert page.url == test_page


def test_browser_session_reports_invalid_navigation() -> None:
    with BrowserSession() as session:
        with pytest.raises(BrowserNavigationError):
            session.open_page("not a valid url")


def test_browser_session_reads_transient_local_page_html() -> None:
    test_page = "data:text/html,<main><h1>Local Job</h1></main>"

    with BrowserSession() as session:
        html = session.read_page_html(test_page)

    assert "<h1>Local Job</h1>" in html
