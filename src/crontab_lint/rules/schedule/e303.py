"""E303: invalid time field value: not a number or known name, or empty."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import ItemSyntax, ValueSyntax, is_number
from crontab_lint.rules import ParseRule, register

E303 = register(ParseRule("E303", "invalid time field value: not a number or known name, or empty"))


@E303.reads(ItemSyntax)
def _item(item: ItemSyntax) -> Iterator[Diagnostic]:
    if not item.text:
        yield Diagnostic(E303, item.line, item.column, f"empty element in {item.spec.name} list")


@E303.reads(ValueSyntax)
def _value(value: ValueSyntax) -> Iterator[Diagnostic]:
    text = value.text
    if not is_number(text) and text.lower() not in value.spec.names:
        yield Diagnostic(
            E303, value.line, value.column, f"invalid {value.spec.name} value {text!r}"
        )
