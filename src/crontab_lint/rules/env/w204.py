"""W204: variable is ignored by the dialect."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

W204 = register(Check("W204", "variable is ignored by the dialect"))


@W204.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    name = assignment.name
    if dialect.environment and dialect.variables is not None and not assignment.honored:
        yield Diagnostic(
            W204,
            assignment.line,
            assignment.name_column,
            f"{name} is ignored by {dialect.name}, which only reads "
            f"{', '.join(sorted(dialect.variables))}",
        )
    elif assignment.honored and name in dialect.passed_only:
        yield Diagnostic(
            W204,
            assignment.line,
            assignment.name_column,
            f"{name} is not supported by {dialect.name}: it is only passed to the "
            "environment of each job",
        )
