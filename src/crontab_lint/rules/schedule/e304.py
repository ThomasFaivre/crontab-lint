"""E304: time field value out of range."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import ValueSyntax, is_number, maximum
from crontab_lint.rules import ParseRule, register

E304 = register(ParseRule("E304", "time field value out of range"))


@E304.reads(ValueSyntax)
def _value(value: ValueSyntax) -> Iterator[Diagnostic]:
    if not is_number(value.text):
        return
    spec = value.spec
    highest = maximum(spec, value.dialect)
    number = int(value.text)
    if not spec.minimum <= number <= highest:
        yield Diagnostic(
            E304,
            value.line,
            value.column,
            f"{spec.name} value {number} out of range {spec.minimum}-{highest}",
        )
