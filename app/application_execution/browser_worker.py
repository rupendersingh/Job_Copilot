"""A dedicated thread that owns one ``BrowserSession`` for the life of one operation.

Playwright's sync API is bound to the thread that started it, but the page must
stay open between the preview, the user's confirmation and the final human
inspection, across separate HTTP requests. All browser work therefore runs on
this thread; request threads submit callables and wait for the result.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any, TypeVar

from app.browser.browser_session import BrowserSession

T = TypeVar("T")
_STOP = object()


class WorkerClosedError(RuntimeError):
    """The browser has been released; no further browser work is possible."""


class BrowserWorker:
    def __init__(self, session_factory: Callable[[], BrowserSession]) -> None:
        self._factory = session_factory
        self._queue: queue.Queue[Any] = queue.Queue()
        self._thread = threading.Thread(target=self._run, name="jobcopilot-browser", daemon=True)
        self._ready: Future[None] = Future()
        self._closed = False
        self._pending = 0  # calls queued or running; guarded by ``_pending_lock``
        self._pending_lock = threading.Lock()
        self.session: BrowserSession | None = None

    def start(self) -> None:
        """Launch the browser; raises the launch error (for example ``BrowserLaunchError``)."""
        self._thread.start()
        self._ready.result()

    @property
    def is_open(self) -> bool:
        return not self._closed and self._thread.is_alive()

    def call(self, function: Callable[[BrowserSession], T], timeout: float = 180.0) -> T:
        if not self.is_open:
            raise WorkerClosedError("The browser has been released.")
        future: Future[T] = Future()
        with self._pending_lock:
            self._pending += 1
        self._queue.put((function, future))
        return future.result(timeout=timeout)

    def probe(self, function: Callable[[BrowserSession], T], timeout: float = 10.0) -> T | None:
        """Run a short read-only check only while the worker is idle.

        Returns ``None`` when a call is queued or running (the browser is in use by this process, so
        a probe would only wait behind it). Added in Milestone 11 so a browser window the user closed
        is detected instead of being reported as open.
        """
        with self._pending_lock:
            busy = self._pending > 0
        if busy:
            return None
        return self.call(function, timeout=timeout)

    def close(self, timeout: float = 30.0) -> None:
        """Release the browser (context, browser and Playwright). Safe to call repeatedly."""
        if self._closed:
            return
        self._closed = True
        self._queue.put(_STOP)
        if self._thread.is_alive() and threading.current_thread() is not self._thread:
            self._thread.join(timeout)

    def _run(self) -> None:
        try:
            session = self._factory()
            session.__enter__()
        except BaseException as error:  # launch failure: report to start()
            self._ready.set_exception(error)
            return
        self.session = session
        self._ready.set_result(None)
        try:
            while True:
                item = self._queue.get()
                if item is _STOP:
                    break
                function, future = item
                try:
                    if not future.set_running_or_notify_cancel():
                        continue
                    try:
                        future.set_result(function(session))
                    except BaseException as error:
                        future.set_exception(error)
                finally:
                    with self._pending_lock:
                        self._pending -= 1
        finally:
            try:
                session.close()
            except Exception:
                pass
            # Anything still queued gets a clear error instead of hanging.
            while True:
                try:
                    leftover = self._queue.get_nowait()
                except queue.Empty:
                    break
                if leftover is not _STOP:
                    leftover[1].set_exception(WorkerClosedError("The browser has been released."))
