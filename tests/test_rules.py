import importlib
import pkgutil
import re
from pathlib import Path

import pytest

from crontab_lint import rules
from crontab_lint.diagnostics import Severity
from crontab_lint.directives import Selector
from crontab_lint.rules import (
    CLASSES,
    RULES,
    Check,
    ParseRule,
    Rule,
    Status,
    check_syntax,
    register,
)
from helpers import code_messages

ROOT = Path(__file__).parent.parent
SOURCES = ROOT / "src" / "crontab_lint"
CODE_RE = re.compile(r"\b[EWNS]\d{3}\b")
# The package of the rules of each class.
PACKAGES = {
    "1": "layout",
    "2": "env",
    "3": "schedule",
    "4": "user",
    "5": "cmd",
    "9": "directives",
}


@pytest.mark.parametrize("code", RULES)
def test_code_format(code: str) -> None:
    assert re.fullmatch(r"[EWNS]\d{3}", code)
    assert code[1] in CLASSES
    rule = RULES[code]
    assert rule.code == code
    severities = {
        "E": Severity.ERROR,
        "W": Severity.WARNING,
        "N": Severity.NOTE,
        "S": Severity.STYLE,
    }
    assert rule.severity is severities[code[0]]


def test_rules_md_documents_every_rule() -> None:
    text = (ROOT / "RULES.md").read_text()
    assert "## Deprecated rules" in text
    assert "## Obsolete rules" in text
    active, _, retired = text.partition("## Deprecated rules")
    deprecated, _, obsolete = retired.partition("## Obsolete rules")
    row = re.compile(r"^\| ([EWNS]\d{3}) \| (.*) \|$", re.MULTILINE)

    def documented(section: str) -> list[tuple[str, ...]]:
        # All the columns but the description, which is the last one.
        return [(m[1], *m[2].split(" | ")[:-1]) for m in row.finditer(section)]

    def columns(code: str, rule: Rule) -> tuple[str, ...]:
        if rule.status is Status.ACTIVE:
            return (code, str(rule.severity))
        return (
            code,
            rule.replaced_by or "none",
            rule.deprecated_in or "unknown",
            rule.obsolete_in or "not planned",
        )

    def registered(status: Status) -> list[tuple[str, ...]]:
        return [columns(code, rule) for code, rule in RULES.items() if rule.status is status]

    assert documented(active) == registered(Status.ACTIVE)
    # Each active rule is in the subsection of its class.
    for subsection in active.split("\n### ")[1:]:
        heading = subsection.partition("\n")[0]
        classes = {CLASSES[cells[0][1]].capitalize() for cells in documented(subsection)}
        assert classes == {heading}
    assert documented(deprecated) == registered(Status.DEPRECATED)
    assert documented(obsolete) == registered(Status.OBSOLETE)


@pytest.mark.usefixtures("retired_rules")
def test_retired_rules_name_their_releases() -> None:
    for rule in RULES.values():
        match rule.status:
            case Status.ACTIVE:
                assert rule.deprecated_in is None
                assert rule.obsolete_in is None
            case Status.DEPRECATED:
                assert rule.deprecated_in is not None
            case Status.OBSOLETE:
                assert rule.obsolete_in is not None


def test_only_reported_codes_are_named() -> None:
    reported = {code for code, rule in RULES.items() if rule.status is not Status.OBSOLETE}
    for path in SOURCES.rglob("*.py"):
        # The module of an obsolete rule still names it.
        assert set(CODE_RE.findall(path.read_text())) - {path.stem.upper()} <= reported


@pytest.mark.parametrize("rule", RULES.values(), ids=list(RULES))
def test_rule_module(rule: Rule) -> None:
    module = f"crontab_lint.rules.{PACKAGES[rule.code[1]]}.{rule.code.lower()}"
    assert importlib.import_module(module).__doc__ == f"{rule.code}: {rule.summary}."
    if rule.status is Status.OBSOLETE:
        assert type(rule) is Rule
        return
    assert isinstance(rule, Check | ParseRule)
    assert rule.readers
    assert {function.__module__ for function in rule.readers.values()} == {module}
    # The directives are read before the crontab.
    assert isinstance(rule, ParseRule) or rule.code[1] != "9"


def test_every_module_registers_one_rule() -> None:
    modules = [
        module
        for module in pkgutil.walk_packages(rules.__path__, f"{rules.__name__}.")
        # The rule modules are in the subpackages, and the modules starting
        # with '_' hold what several rules share.
        if not module.ispkg
        and module.name.rpartition(".")[0] != rules.__name__
        and not module.name.rpartition(".")[2].startswith("_")
    ]
    assert len(modules) == len(RULES)


def test_rule_modules_register_themselves() -> None:
    for path in SOURCES.rglob("*.py"):
        if path.relative_to(SOURCES).parts[0] != "rules":
            assert "crontab_lint.rules." not in path.read_text(), path


def test_register_twice() -> None:
    with pytest.raises(ValueError, match="W301 is registered twice"):
        register(RULES["W301"])


@pytest.mark.parametrize("rule", RULES.values(), ids=list(RULES))
def test_replacement(rule: Rule) -> None:
    if rule.replaced_by is not None:
        assert rule.status is not Status.ACTIVE
        assert RULES[rule.replaced_by].status is Status.ACTIVE


def test_every_rule_is_tested() -> None:
    tests = "".join(
        path.read_text()
        for path in (ROOT / "tests").glob("test_*.py")
        if path.name != "test_rules.py"
    )
    assert set(RULES) - set(CODE_RE.findall(tests)) == set()


@pytest.mark.parametrize(
    ("selector", "expected"),
    [
        ("W201", True),
        ("W2", True),
        ("W", True),
        ("E9", True),
        ("N", True),
        ("N2", True),
        ("N1", False),
        ("S", True),
        ("S3", True),
        ("S2", False),
        ("", False),
        ("W999", False),
        ("W8", False),
        ("w001", False),
        ("X", False),
        ("X101", False),
        ("W0011", False),
    ],
)
def test_unknown_selector(selector: str, expected: bool) -> None:
    errors = code_messages(check_syntax(Selector(selector, 0, 0)), "E902")
    assert errors == ([] if expected else [f"unknown rule code or prefix {selector!r}"])


@pytest.mark.usefixtures("retired_rules")
@pytest.mark.parametrize(
    ("selector", "expected"),
    [
        ("W208", None),
        ("E298", "use W203 instead of E298: deprecated since 1.3, obsolete since 2.0"),
        ("E299", "E299 is no longer reported: obsolete since 2.0"),
        ("E2", None),
    ],
)
def test_obsolete_selector(selector: str, expected: str | None) -> None:
    errors = code_messages(check_syntax(Selector(selector, 0, 0)), "E904")
    assert errors == ([] if expected is None else [expected])


@pytest.mark.usefixtures("retired_rules")
@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("W208", "W208 will be replaced by W299: deprecated since 1.3, obsolete in 2.0"),
        ("W207", "W207 will be removed: deprecated since 1.3"),
        ("E298", None),
        ("W2", None),
    ],
)
def test_deprecated_selector(code: str, expected: str | None) -> None:
    warnings = code_messages(check_syntax(Selector(code, 0, 0)), "W902")
    assert warnings == ([] if expected is None else [expected])
