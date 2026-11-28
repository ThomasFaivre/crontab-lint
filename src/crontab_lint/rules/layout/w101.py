"""W101: trailing backslash, but the dialect does not join lines."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Statement

W101 = register(Check("W101", "trailing backslash, but the dialect does not join lines"))


@W101.reads(Statement)
def _check(statement: Statement, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if statement.text.endswith("\\") and not dialect.line_continuation:
        yield Diagnostic(
            W101,
            statement.line,
            len(statement.text),
            f"{dialect.name} does not join lines: the backslash is kept and the next line "
            "is a separate entry",
        )
