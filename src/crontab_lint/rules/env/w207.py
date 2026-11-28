"""W207: MAILTO or MAILFROM contains characters cron refuses to mail with."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.env._mail import address_problem
from crontab_lint.syntax import Assignment

W207 = register(Check("W207", "MAILTO or MAILFROM contains characters cron refuses to mail with"))


@W207.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    problem = address_problem(assignment, dialect)
    if problem is None or dialect.mailto_checked_on_install:
        return
    column, reason = problem
    if assignment.name == "MAILTO":
        consequence = "it sends no mail, job output is lost"
    else:
        consequence = "it uses the default sender"
    yield Diagnostic(
        W207,
        assignment.line,
        column,
        f"{assignment.name} {reason}: {dialect.name} refuses it when sending mail, so "
        f"{consequence}",
    )
