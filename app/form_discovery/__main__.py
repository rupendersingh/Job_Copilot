"""Supervised command-line trigger for one read-only form discovery.

Usage::

    .\\.venv\\Scripts\\python.exe -m app.form_discovery <greenhouse-url> [--headed]

The report is printed to stdout as JSON and is not saved anywhere.
"""

from __future__ import annotations

import argparse
import sys

from pydantic import ValidationError

from app.browser.browser_session import BrowserSession
from app.form_discovery.models import DiscoveryRequest
from app.form_discovery.service import FormDiscoveryService


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.form_discovery",
                                     description="Run one read-only Greenhouse form discovery and print the report.")
    parser.add_argument("url", help="Public Greenhouse application URL")
    parser.add_argument("--headed", action="store_true", help="Show the browser window while inspecting")
    parser.add_argument("--timeout-ms", type=int, default=30_000, help="Navigation and load timeout (default 30000)")
    args = parser.parse_args(argv)

    try:
        request = DiscoveryRequest(application_url=args.url)
    except ValidationError as error:
        print(f"Invalid URL: {error.errors()[0]['msg']}", file=sys.stderr)
        return 2

    service = FormDiscoveryService(
        session_factory=lambda: BrowserSession(headless=not args.headed, timeout_ms=args.timeout_ms)
    )
    report = service.discover(request.application_url)
    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
