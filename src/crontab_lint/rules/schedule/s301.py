"""S301: useless step /1: */1 is the same as *."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

S301 = register(Check("S301", "useless step /1: */1 is the same as *"))


@S301.reads(Field)
def _check(field: Field, _context: Context) -> Iterator[Diagnostic]:
    for item in field.items:
        if item.step == 1 and item.span:
            yield Diagnostic(
                S301,
                field.line,
                field.column(item.step_offset),
                f"useless step: {item.text!r} is the same as {item.base!r}",
            )
