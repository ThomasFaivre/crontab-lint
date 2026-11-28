"""W503: missing command: the dialect runs nothing or ignores the line."""

from collections.abc import Iterator
from typing import assert_never

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import MissingCommand
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

W503 = register(Check("W503", "missing command: the dialect runs nothing or ignores the line"))


@W503.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if not job.complete or job.command is not None:
        return
    match dialect.missing_command:
        case MissingCommand.ERROR:
            return  # E501
        case MissingCommand.EMPTY:
            message = f"missing command: {dialect.name} runs an empty command"
        case MissingCommand.IGNORED:
            message = f"missing command: {dialect.name} ignores the line"
        case _:
            assert_never(dialect.missing_command)
    yield Diagnostic(W503, job.line, len(job.content) + 1, message)
