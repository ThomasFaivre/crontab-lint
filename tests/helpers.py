"""Shortcuts to lint a crontab in the tests."""

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import VIXIE, Dialect
from crontab_lint.directives import Operation
from crontab_lint.linter import Settings, lint


def operations(*specs: str) -> tuple[Operation, ...]:
    """Build operations: ``-W201`` disables W201, ``+W2`` enables W2xx."""
    return tuple(Operation(spec[1:], spec[0] == "-") for spec in specs)


def _lint(
    text: str, dialect: Dialect, *, system: bool, rules: tuple[str, ...], add_newline: bool
) -> list[Diagnostic]:
    if add_newline and text and not text.endswith("\n"):
        text += "\n"
    return lint(text, overrides=Settings(dialect=dialect, system=system, rules=operations(*rules)))


# Defaults of issues() and messages():
# - Vixie cron, as it supports most of the syntax;
# - W201 disabled, as any crontab with jobs and without MAILTO gets it: pass
#   rules=() to keep it;
# - the final newline added if missing: pass add_newline=False to leave it out.
NO_W201 = ("-W201",)


def issues(
    text: str,
    dialect: Dialect = VIXIE,
    *,
    system: bool = False,
    rules: tuple[str, ...] = NO_W201,
    add_newline: bool = True,
) -> list[tuple[int, int, str]]:
    """Lint ``text`` and return ``(line, column, code)`` for each diagnostic."""
    diagnostics = _lint(text, dialect, system=system, rules=rules, add_newline=add_newline)
    return [(d.line, d.column, d.code) for d in diagnostics]


def messages(
    text: str,
    dialect: Dialect = VIXIE,
    *,
    system: bool = False,
    rules: tuple[str, ...] = NO_W201,
    add_newline: bool = True,
) -> list[str]:
    """Lint ``text`` and return the message of each diagnostic."""
    diagnostics = _lint(text, dialect, system=system, rules=rules, add_newline=add_newline)
    return [d.message for d in diagnostics]


def code_messages(diagnostics: list[Diagnostic], code: str) -> list[str]:
    """Return the messages of the diagnostics with this code."""
    return [d.message for d in diagnostics if d.code == code]
