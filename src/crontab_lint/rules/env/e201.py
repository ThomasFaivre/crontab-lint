"""E201: environment assignments are not supported by the dialect."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

E201 = register(Check("E201", "environment assignments are not supported by the dialect"))


@E201.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if not dialect.environment:
        yield Diagnostic(
            E201,
            assignment.line,
            assignment.name_column,
            f"environment assignments are not supported by {dialect.name}",
        )
