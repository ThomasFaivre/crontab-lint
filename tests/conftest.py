from dataclasses import replace
from pathlib import Path

import pytest

from crontab_lint.rules import RULES, Rule, Status


@pytest.fixture
def retired_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deprecate or obsolete some rules, as no real one is yet.

    W208 and W207 are still reported, unlike E298 and E299.
    """
    rules = [
        replace(
            RULES["W208"],
            status=Status.DEPRECATED,
            replaced_by="W299",
            deprecated_in="1.3",
            obsolete_in="2.0",
        ),
        Rule("W299", "replacement of W208"),
        replace(RULES["W207"], status=Status.DEPRECATED, deprecated_in="1.3"),
        Rule(
            "E298",
            "replaced by W203",
            Status.OBSOLETE,
            "W203",
            deprecated_in="1.3",
            obsolete_in="2.0",
        ),
        Rule("E299", "no longer reported", Status.OBSOLETE, obsolete_in="2.0"),
    ]
    for rule in rules:
        monkeypatch.setitem(RULES, rule.code, rule)


@pytest.fixture(autouse=True)
def _no_configuration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's configuration files out of reach of the tests.

    Each test runs in an empty directory, with an empty XDG_CONFIG_HOME.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
