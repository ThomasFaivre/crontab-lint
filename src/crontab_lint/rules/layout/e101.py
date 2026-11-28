"""E101: line is neither a job, an environment assignment nor a comment."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import ParseRule, register
from crontab_lint.syntax import UnknownLine

E101 = register(ParseRule("E101", "line is neither a job, an environment assignment nor a comment"))


@E101.reads(UnknownLine)
def _line(line: UnknownLine) -> Iterator[Diagnostic]:
    yield Diagnostic(
        E101, line.line, line.column, "expected a job or an environment assignment (NAME=value)"
    )
