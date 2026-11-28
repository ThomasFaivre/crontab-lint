"""W304: day-of-month step counts from day 0: */2 matches even days."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

W304 = register(Check("W304", "day-of-month step counts from day 0: */2 matches even days"))

# Days listed in the message before "...".
_DAYS_SHOWN = 3


@W304.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    for item in field.items:
        days = item.values
        if item.from_zero and item.step != 1 and days:
            shown = ", ".join(map(str, days[:_DAYS_SHOWN]))
            if len(days) > _DAYS_SHOWN:
                shown += ", ..."
            yield Diagnostic(
                W304,
                field.line,
                field.column(item.offset),
                f"{context.dialect.name} counts day-of-month steps from day 0: "
                f"{item.text!r} matches day{'s' if len(days) > 1 else ''} {shown}",
            )
