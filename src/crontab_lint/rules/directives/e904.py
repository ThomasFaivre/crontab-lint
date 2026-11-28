"""E904: obsolete rule code in directive."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.directives import Selector
from crontab_lint.rules import RULES, ParseRule, Status, register

E904 = register(ParseRule("E904", "obsolete rule code in directive"))


@E904.reads(Selector)
def _selector(selector: Selector) -> Iterator[Diagnostic]:
    # The rule was deprecated before, and the message names its replacement.
    # Prefixes never name one rule, so they stay valid.
    text = selector.text
    rule = RULES.get(text)
    if rule is None or rule.status is not Status.OBSOLETE:
        return
    if rule.replaced_by is None:
        message = f"{text} is no longer reported: {rule.releases}"
    else:
        message = f"use {rule.replaced_by} instead of {text}: {rule.releases}"
    yield Diagnostic(E904, selector.line, selector.column, message)
