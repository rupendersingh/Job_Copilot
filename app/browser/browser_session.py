"""Small, fail-closed Playwright browser lifecycle wrapper."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

T = TypeVar("T")


class BrowserSessionError(RuntimeError):
    """Base error for an unavailable or unsafe browser session."""


class BrowserLaunchError(BrowserSessionError):
    """Raised when Playwright or Chromium cannot be started."""


class BrowserNavigationError(BrowserSessionError):
    """Raised when a page cannot be safely opened."""


class BrowserShutdownError(BrowserSessionError):
    """Raised when browser resources cannot be closed cleanly."""


@dataclass(frozen=True)
class PageDetails:
    """Minimal, non-sensitive information read from an opened page."""

    title: str
    url: str


class BrowserSession:
    """Launch a temporary Chromium session and reliably release its resources.

    The session deliberately uses no persistent browser profile, cookies, or
    credentials. It is limited to opening pages for the current process.
    """

    def __init__(self, *, headless: bool = True, timeout_ms: int = 10_000) -> None:
        self._headless = headless
        self._timeout_ms = timeout_ms
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    def __enter__(self) -> BrowserSession:
        try:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=self._headless)
            self._context = self._browser.new_context()
        except Exception as error:
            self._close_quietly()
            raise BrowserLaunchError("Could not launch Playwright Chromium.") from error
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        try:
            self.close()
        except BrowserShutdownError:
            if exc_type is None:
                raise

    def open_page(self, url: str) -> PageDetails:
        """Open *url* and return the page title and final URL.

        Navigation failures close the page and surface a typed error so callers
        can stop the workflow rather than treating uncertain browser state as a
        success.
        """
        if self._context is None:
            raise BrowserSessionError("BrowserSession must be started before opening a page.")

        page: Page | None = None
        try:
            page = self._context.new_page()
            page.set_default_navigation_timeout(self._timeout_ms)
            page.goto(url, wait_until="domcontentloaded")
            return PageDetails(title=page.title(), url=page.url)
        except Exception as error:
            if page is not None:
                try:
                    page.close()
                except Exception:
                    pass
            raise BrowserNavigationError(f"Could not open page: {url}") from error

    def read_page_html(self, url: str) -> str:
        """Return transient rendered HTML for one page without persisting it."""
        if self._context is None:
            raise BrowserSessionError("BrowserSession must be started before reading a page.")
        page: Page | None = None
        try:
            page = self._context.new_page()
            page.set_default_navigation_timeout(self._timeout_ms)
            page.goto(url, wait_until="domcontentloaded")
            return page.content()
        except Exception as error:
            raise BrowserNavigationError(f"Could not read page: {url}") from error
        finally:
            if page is not None:
                try:
                    page.close()
                except Exception:
                    pass

    def open_interactive_page(self, url: str) -> Page:
        """Open *url* and return the live page, which stays open until the session closes.

        Used only by the controlled-filling milestone: the caller keeps the page for
        a later, explicitly confirmed step and for human inspection. The page lives
        in the temporary, non-persistent context and is released by ``close``.
        Navigation failures close the page and raise ``BrowserNavigationError``.
        """
        if self._context is None:
            raise BrowserSessionError("BrowserSession must be started before opening a page.")
        page: Page | None = None
        try:
            page = self._context.new_page()
            page.set_default_navigation_timeout(self._timeout_ms)
            page.set_default_timeout(self._timeout_ms)
            page.goto(url, wait_until="domcontentloaded")
            return page
        except Exception as error:
            if page is not None:
                try:
                    page.close()
                except Exception:
                    pass
            raise BrowserNavigationError(f"Could not open page: {url}") from error

    def inspect_page(self, url: str, inspector: Callable[[Page], T]) -> T:
        """Open *url*, run a read-only *inspector*, and always close the page.

        Navigation failures raise ``BrowserNavigationError``. Inspector
        exceptions propagate unchanged after the page has been closed.
        """
        if self._context is None:
            raise BrowserSessionError("BrowserSession must be started before inspecting a page.")
        page: Page | None = None
        try:
            try:
                page = self._context.new_page()
                page.set_default_navigation_timeout(self._timeout_ms)
                page.set_default_timeout(self._timeout_ms)
                page.goto(url, wait_until="domcontentloaded")
            except Exception as error:
                raise BrowserNavigationError(f"Could not open page: {url}") from error
            return inspector(page)
        finally:
            if page is not None:
                try:
                    page.close()
                except Exception:
                    pass

    def close(self) -> None:
        """Close the temporary context, browser, and Playwright runtime."""
        resources = ("_context", "_browser", "_playwright")
        errors: list[Exception] = []
        for attribute in resources:
            resource = getattr(self, attribute)
            setattr(self, attribute, None)
            if resource is None:
                continue
            try:
                resource.close() if attribute != "_playwright" else resource.stop()
            except Exception as error:
                errors.append(error)
        if errors:
            raise BrowserShutdownError("Could not close all Playwright resources.") from errors[0]

    def _close_quietly(self) -> None:
        try:
            self.close()
        except BrowserShutdownError:
            pass
