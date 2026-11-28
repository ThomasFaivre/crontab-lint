"""W303: reversed range wraps around, e.g. hours 22-2 are 22-23,0-2."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import ReversedRange
from crontab_lint.fields import Field, maximum
from crontab_lint.rules import Check, Context, register

W303 = register(Check("W303", "reversed range wraps around, e.g. hours 22-2 are 22-23,0-2"))


@W303.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if dialect.reversed_range is not ReversedRange.WRAP:
        return
    spec = field.spec
    for item in field.items:
        if item.reversed:
            yield Diagnostic(
                W303,
                field.line,
                field.column(item.offset),
                f"{spec.name} range {item.base!r} wraps around: "
                f"{item.low}-{maximum(spec, dialect)},{spec.minimum}-{item.high}",
            )
