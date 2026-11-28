"""N201: variable honored or not depending on how cron was built."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

N201 = register(Check("N201", "variable honored or not depending on how cron was built"))


@N201.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    explanation = context.dialect.build_dependent.get(assignment.name)
    if assignment.honored and explanation is not None:
        yield Diagnostic(
            N201, assignment.line, assignment.name_column, f"{explanation}: check your build"
        )
