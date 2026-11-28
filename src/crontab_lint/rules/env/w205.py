"""W205: quotes are kept as part of the value."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

W205 = register(Check("W205", "quotes are kept as part of the value"))


@W205.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    value = assignment.value
    if value is not None and value[:1] in ("'", '"') and not context.dialect.env_strips_quotes:
        yield Diagnostic(
            W205,
            assignment.line,
            assignment.value_column,
            f"{context.dialect.name} keeps the quotes: {assignment.name} is set to {value!r}",
        )
