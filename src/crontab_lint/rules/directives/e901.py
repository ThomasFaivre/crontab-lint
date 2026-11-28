"""E901: invalid crontab-lint directive."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.directives import KEYS, DirectiveSyntax, ItemSyntax
from crontab_lint.rules import ParseRule, register

E901 = register(ParseRule("E901", "invalid crontab-lint directive"))


@E901.reads(DirectiveSyntax)
def _directive(directive: DirectiveSyntax) -> Iterator[Diagnostic]:
    if not directive.items:
        yield Diagnostic(E901, directive.line, directive.column, "empty directive")


@E901.reads(ItemSyntax)
def _item(item: ItemSyntax) -> Iterator[Diagnostic]:
    if item.key not in KEYS:
        message = f"unknown directive {item.key!r} (expected one of: {', '.join(KEYS)})"
        yield Diagnostic(E901, item.line, item.column, message)
    elif not item.value:
        yield Diagnostic(E901, item.line, item.column, f"missing value for {item.key!r}")
