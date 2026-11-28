"""S303: range over the whole field, e.g. 0-59: write *."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import DAY_OF_MONTH, DAY_OF_WEEK, Field, maximum
from crontab_lint.rules import Check, Context, register

S303 = register(Check("S303", "range over the whole field, e.g. 0-59: write *"))


@S303.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    spec = field.spec
    # In the day fields, '*' is not the same: cron matches both days (AND) when
    # one of them starts with '*', either one (OR) otherwise.
    if spec in (DAY_OF_MONTH, DAY_OF_WEEK):
        return
    for item in field.items:
        if item.low == spec.minimum and item.high == maximum(spec, context.dialect):
            step = item.text[len(item.base) :]
            yield Diagnostic(
                S303,
                field.line,
                field.column(item.offset),
                f"{item.base!r} is the whole {spec.name} range: write {'*' + step!r}",
            )
