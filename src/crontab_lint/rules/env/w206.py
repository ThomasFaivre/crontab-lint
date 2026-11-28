"""W206: assignment ignored or truncated by the dialect."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

W206 = register(Check("W206", "assignment ignored or truncated by the dialect"))


@W206.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if assignment.honored and assignment.spaces and not dialect.env_spaces:
        yield Diagnostic(
            W206,
            assignment.line,
            assignment.name_column,
            f"{dialect.name} does not allow spaces around '=': the assignment is ignored",
        )
    elif assignment.first_word is not None:
        yield Diagnostic(
            W206,
            assignment.line,
            assignment.written_column,
            f"{dialect.name} only uses the first word of the value: {assignment.name} is "
            f"set to {assignment.first_word!r}",
        )
