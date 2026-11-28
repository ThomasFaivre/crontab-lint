"""E306: time field syntax not supported by the dialect."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import ItemSyntax, ValueSyntax, is_number
from crontab_lint.rules import ParseRule, register
from crontab_lint.syntax import PrefixSyntax

E306 = register(ParseRule("E306", "time field syntax not supported by the dialect"))


@E306.reads(PrefixSyntax)
def _prefix(prefix: PrefixSyntax) -> Iterator[Diagnostic]:
    dialect = prefix.dialect
    if not dialect.dash_prefix:
        message = f"'-' prefix (no logging) is not supported by {dialect.name}"
        yield Diagnostic(E306, prefix.line, prefix.token.start + 1, message)


@E306.reads(ItemSyntax)
def _item(item: ItemSyntax) -> Iterator[Diagnostic]:
    base, dialect = item.base, item.dialect
    if "~" in base:
        if not dialect.random:
            message = f"random ranges ('~') are not supported by {dialect.name}"
            yield Diagnostic(E306, item.line, item.column + base.index("~"), message)
    elif len(base) < len(item.text) and not dialect.steps:
        message = f"steps ('/') are not supported by {dialect.name}"
        yield Diagnostic(E306, item.line, item.column + len(base), message)


@E306.reads(ValueSyntax)
def _value(value: ValueSyntax) -> Iterator[Diagnostic]:
    text, dialect, spec = value.text, value.dialect, value.spec
    if not is_number(text) and text.lower() in spec.names and not dialect.names:
        message = f"{spec.name} names ({text!r}) are not supported by {dialect.name}"
        yield Diagnostic(E306, value.line, value.column, message)
