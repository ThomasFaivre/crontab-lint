"""S304: single-value range, e.g. 5-5: write 5."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

S304 = register(Check("S304", "single-value range, e.g. 5-5: write 5"))


@S304.reads(Field)
def _check(field: Field, _context: Context) -> Iterator[Diagnostic]:
    for item in field.items:
        if item.low is not None and item.low == item.high:
            yield Diagnostic(
                S304,
                field.line,
                field.column(item.offset),
                f"single-value range {item.base!r}: write {item.base.partition('-')[0]!r}",
            )
