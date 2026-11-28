"""W305: step too large for the range: only its first value matches."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

W305 = register(Check("W305", "step too large for the range: only its first value matches"))


@W305.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    for item in field.items:
        step, span = item.step, item.span
        if step is None or step == 1:
            continue
        if item.from_zero and not item.values:
            yield Diagnostic(
                W305,
                field.line,
                field.column(item.step_offset),
                f"step {step} is too large: {context.dialect.name} counts day-of-month "
                f"steps from day 0, so {item.text!r} matches no day",
            )
        elif not item.from_zero and span and step >= len(span):
            yield Diagnostic(
                W305,
                field.line,
                field.column(item.step_offset),
                f"step {step} is too large for {item.base!r} ({len(span)} values): "
                f"{item.text!r} only matches {span[0]}",
            )
