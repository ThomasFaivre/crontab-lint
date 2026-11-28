"""E502: command starts with '*': likely an extra time field."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

E502 = register(Check("E502", "command starts with '*': likely an extra time field"))


@E502.reads(Job)
def _check(job: Job, _context: Context) -> Iterator[Diagnostic]:
    command = job.command
    if command is not None and command.text.startswith("*"):
        yield Diagnostic(
            E502,
            job.line,
            command.start + 1,
            "command starts with '*': likely an extra time field",
        )
