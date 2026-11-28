"""E902: unknown rule code in directive."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.directives import Selector
from crontab_lint.rules import RULES, ParseRule, register

E902 = register(ParseRule("E902", "unknown rule code in directive"))


@E902.reads(Selector)
def _selector(selector: Selector) -> Iterator[Diagnostic]:
    text = selector.text
    if not text or not any(code.startswith(text) for code in RULES):
        message = f"unknown rule code or prefix {text!r}"
        yield Diagnostic(E902, selector.line, selector.column, message)
