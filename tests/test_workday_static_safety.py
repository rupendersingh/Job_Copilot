"""M15.2: static guardrails across Workday discovery/review/filling dependencies.

Opening the user-supplied posting through BrowserSession is intentional. Browser
lifecycle code and the separate Greenhouse submission package are outside this
boundary. Every discovery, review and execution module is checked, including
new modules added to those packages. This is a source guard, not a JS sandbox.
"""

import ast
from pathlib import Path
import re

import pytest


ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ("form_discovery", "mapping_review", "application_execution")
FORBIDDEN = frozenset({
    "click", "dblclick", "tap", "press", "press_sequentially",
    "insert_text", "dispatch_event", "dispatchEvent", "submit", "requestSubmit",
    "goto", "reload", "go_back", "go_forward", "expect_navigation",
    "evaluate_handle", "add_script_tag", "add_init_script", "send", "send_message",
})
CONTROL_ACTIONS = frozenset({"fill", "select_option", "check", "set_input_files"})
SCRIPT_READERS = {"form_discovery/dom_scan.py", "form_discovery/current_page.py"}
JS_ACTION = re.compile(
    r"\.\s*(?:click|dblclick|submit|requestSubmit|dispatchEvent|open)\s*\("
    r"|\blocation\s*\.\s*(?:assign|replace|reload)\s*\("
    r"|(?:\b(?:window\s*\.\s*|document\s*\.\s*)?location(?:\s*\.\s*(?:href|pathname|search|hash))?\s*=(?!=))"
    r"|\[\s*['\"](?:click|submit|requestSubmit|dispatchEvent)['\"]\s*\]\s*\("
)


def violations(source: str, module: str) -> list[str]:
    """Inspect attribute references as well as calls, so simple aliases cannot hide actions."""
    tree = ast.parse(source)
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            name = node.attr
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
            name = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else None
        else:
            name = None
        if name in FORBIDDEN:
            problems.append(f"{node.lineno}: forbidden browser action {name}")
        # RawControl.type is data; only a call to .type is a browser action.
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "type":
            problems.append(f"{node.lineno}: forbidden browser action type")
        if name in CONTROL_ACTIONS and module != "application_execution/fill_executor.py":
            problems.append(f"{node.lineno}: control writes must use the shared executor")
        if name == "evaluate" and module not in SCRIPT_READERS:
            problems.append(f"{node.lineno}: scripts must use the read-only scanners")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and JS_ACTION.search(node.value):
            problems.append(f"{node.lineno}: possible script navigation or submission")
    return problems


def test_workday_packages_have_no_navigation_save_add_or_submit_actions():
    paths = [path for package in PACKAGES for path in (ROOT / "app" / package).rglob("*.py")]
    assert paths
    problems = []
    for path in paths:
        module = path.relative_to(ROOT / "app").as_posix()
        problems.extend(f"{module}: {problem}" for problem in violations(path.read_text(encoding="utf-8"), module))
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("source", [
    "page.get_by_role('button', name='Next').click()",
    "page.get_by_role('button', name='Save').click()",
    "page.get_by_role('button', name='Add').click()",
    "page.get_by_role('button', name='Submit').click()",
    "action = page.click\naction('button')",
    "getattr(page, 'click')('button')",
    "page.keyboard.press('Enter')",
    "page.goto('https://example.test')",
    "page.locator('form').dispatch_event('submit')",
    "page.evaluate(\"document.querySelector('form').requestSubmit()\")",
    "script = \"window.location.href = '/next'\"",
    "script = \"location.replace('/next')\"",
    "script = \"document.querySelector('button')['click']()\"",
    "locator.fill('unapproved')",
])
def test_guard_rejects_forbidden_action_examples(source):
    assert violations(source, "form_discovery/workday_fill.py")


def test_read_only_script_exception_does_not_allow_scripted_clicks():
    source = "page.evaluate(\"document.querySelector('button').click()\")"
    assert violations(source, "form_discovery/dom_scan.py")


def test_guard_allows_read_only_inspection_and_shared_executor():
    assert not violations("page.evaluate('() => document.title')", "form_discovery/dom_scan.py")
    assert not violations("locator.fill(operation.value)", "application_execution/fill_executor.py")
    assert not violations("locator.input_value()", "application_execution/readback_verifier.py")
