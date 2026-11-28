"""S302: day-of-week */7 only matches Sunday (0 and 7): write 0."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import DAY_OF_WEEK, Field
from crontab_lint.rules import Check, Context, register

S302 = register(Check("S302", "day-of-week */7 only matches Sunday (0 and 7): write 0"))


@S302.reads(Field)
def _check(field: Field, _context: Context) -> Iterator[Diagnostic]:
    if field.spec is not DAY_OF_WEEK:
        return
    for item in field.items:
        step = item.step
        if step is not None and 1 < step < len(item.span) and set(item.values) == {0, 7}:
            yield Diagnostic(
                S302,
                field.line,
                field.column(item.step_offset),
                f"{item.text!r} only matches Sunday (0 and 7): write '0'",
            )
