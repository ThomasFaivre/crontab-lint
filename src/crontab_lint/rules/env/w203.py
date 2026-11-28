"""W203: MAILTO is empty: no mail is sent, errors go unnoticed."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

W203 = register(Check("W203", "MAILTO is empty: no mail is sent, errors go unnoticed"))


@W203.reads(Assignment)
def _check(assignment: Assignment, _context: Context) -> Iterator[Diagnostic]:
    if assignment.name == "MAILTO" and assignment.value == "":
        yield Diagnostic(
            W203,
            assignment.line,
            assignment.value_column,
            "MAILTO is empty: no mail is sent, job errors go unnoticed",
        )
