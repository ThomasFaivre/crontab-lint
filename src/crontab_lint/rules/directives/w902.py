"""W902: deprecated rule code."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.directives import Selector
from crontab_lint.rules import RULES, ParseRule, Status, register

W902 = register(ParseRule("W902", "deprecated rule code"))


@W902.reads(Selector)
def _selector(selector: Selector) -> Iterator[Diagnostic]:
    text = selector.text
    rule = RULES.get(text)
    if rule is None or rule.status is not Status.DEPRECATED:
        return
    if rule.replaced_by is None:
        message = f"{text} will be removed: {rule.releases}"
    else:
        message = f"{text} will be replaced by {rule.replaced_by}: {rule.releases}"
    yield Diagnostic(W902, selector.line, selector.column, message)
