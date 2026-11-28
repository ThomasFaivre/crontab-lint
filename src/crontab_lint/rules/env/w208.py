"""W208: RANDOM_DELAY is not a number of minutes from 0 to 1440."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Assignment

W208 = register(Check("W208", "RANDOM_DELAY is not a number of minutes from 0 to 1440"))

# In minutes.
_MAX_RANDOM_DELAY = 1440


@W208.reads(Assignment)
def _check(assignment: Assignment, context: Context) -> Iterator[Diagnostic]:
    value = assignment.value
    if assignment.name != "RANDOM_DELAY" or value is None or not context.dialect.random_delay:
        return
    is_number = value.isascii() and value.isdecimal()
    if not is_number or int(value) > _MAX_RANDOM_DELAY:
        yield Diagnostic(
            W208,
            assignment.line,
            assignment.value_column,
            f"RANDOM_DELAY must be a number of minutes from 0 to {_MAX_RANDOM_DELAY}, "
            f"not {value!r}",
        )
