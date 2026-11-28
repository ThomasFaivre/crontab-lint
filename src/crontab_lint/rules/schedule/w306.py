"""W306: reversed range, e.g. 5-1: cron accepts it, but it matches nothing."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import ReversedRange
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

W306 = register(Check("W306", "reversed range, e.g. 5-1: cron accepts it, but it matches nothing"))


@W306.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if dialect.reversed_range is ReversedRange.WRAP:
        return
    for item in field.items:
        if item.reversed:
            yield Diagnostic(
                W306,
                field.line,
                field.column(item.offset),
                f"{field.spec.name} range {item.base!r} is reversed: {dialect.name} accepts "
                "it, but it matches nothing",
            )
