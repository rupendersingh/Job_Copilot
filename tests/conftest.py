"""Shared test configuration.

The restricted-question list is switched off in the shipped app (user decision
2026-11-22, ``app.field_mapping.safety_rules.RESTRICTED_QUESTIONS_ENABLED``).
The existing suites keep testing the full list so it is ready to be reactivated;
tests marked ``shipped_safety_rules`` run with the shipped setting instead.
"""

from __future__ import annotations

import pytest

from app.field_mapping import safety_rules


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "shipped_safety_rules: run with the restricted-question switch as shipped")


@pytest.fixture(autouse=True)
def _full_restricted_list(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("shipped_safety_rules") is None:
        monkeypatch.setattr(safety_rules, "RESTRICTED_QUESTIONS_ENABLED", True)
