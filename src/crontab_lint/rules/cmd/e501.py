"""E501: missing command."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import MissingCommand
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

E501 = register(Check("E501", "missing command"))


@E501.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    missing = job.complete and job.command is None
    if missing and context.dialect.missing_command is MissingCommand.ERROR:
        yield Diagnostic(E501, job.line, len(job.content) + 1, "missing command")
