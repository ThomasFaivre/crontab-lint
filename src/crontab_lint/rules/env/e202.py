"""E202: MAILTO or MAILFROM contains characters crontab refuses."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.env._mail import address_problem
from crontab_lint.syntax import Assignment

E202 = register(Check("E202", "MAILTO or MAILFROM contains characters crontab refuses"))


@E202.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    problem = address_problem(assignment, dialect)
    if problem is not None and dialect.mailto_checked_on_install:
        column, reason = problem
        yield Diagnostic(
            E202, assignment.line, column, f"{assignment.name} {reason} in {dialect.name}"
        )
