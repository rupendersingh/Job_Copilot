"""Transient browser reader for accessible rendered job-page HTML."""

from app.browser.browser_session import BrowserNavigationError, BrowserSession


class JobPageReadError(RuntimeError):
    """Raised when accessible job-page content cannot be read safely."""


class JobPageReader:
    def read(self, source_url: str) -> str:
        try:
            with BrowserSession() as session:
                return session.read_page_html(source_url)
        except BrowserNavigationError as error:
            raise JobPageReadError(f"Could not read job page: {source_url}") from error
