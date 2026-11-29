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
    widget_clicks = set()
    widget_writes = set()
    if module == "form_discovery/workday_widgets.py":
        for function in tree.body:
            if isinstance(function, ast.FunctionDef) and function.name == "choose_phone_type":
                widget_clicks = {id(node.func) for node in ast.walk(function)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "click" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id in {"button", "option"}}
            if isinstance(function, ast.FunctionDef) and function.name == "execute_widget":
                widget_writes = {id(node.func) for node in ast.walk(function)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"fill", "set_input_files"}}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"locator", "get_by_role", "get_by_text"}:
                arguments = list(node.args) + [keyword.value for keyword in node.keywords]
                if any(isinstance(value, ast.Constant) and isinstance(value.value, str) and
                       re.search(r"^(?:Next|Save(?: and Continue)?|Add|Submit)$|pageFooter(?:Next|Back)Button|add-button",
                                 value.value, re.I) for value in arguments):
                    problems.append(f"{node.lineno}: forbidden navigation/action target")
        if isinstance(node, ast.Attribute):
            name = node.attr
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
            name = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else None
        else:
            name = None
        if name in FORBIDDEN and id(node) not in widget_clicks:
            problems.append(f"{node.lineno}: forbidden browser action {name}")
        # RawControl.type is data; only a call to .type is a browser action.
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "type":
            problems.append(f"{node.lineno}: forbidden browser action type")
        if name in CONTROL_ACTIONS and module != "application_execution/fill_executor.py" and id(node) not in widget_writes:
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


@pytest.mark.parametrize("source", [
    "page.get_by_role('button',name='Next').click()",
    "def execute_widget():\n    page.locator('button').click()",
    "def choose_phone_type():\n    page.locator('button').click()",
    "def choose_phone_type():\n    button.press('Enter')",
    "def other():\n    part.fill('unapproved')",
])
def test_widget_exception_rejects_actions_outside_narrow_calls(source):
    assert violations(source, "form_discovery/workday_widgets.py")
