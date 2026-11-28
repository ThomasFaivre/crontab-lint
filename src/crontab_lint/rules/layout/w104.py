"""W104: carriage return ending a job: cron keeps it in the command."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

W104 = register(Check("W104", "carriage return ending a job: cron keeps it in the command"))


@W104.reads(Job)
def _check(job: Job, _context: Context) -> Iterator[Diagnostic]:
    # Cron strips the carriage return from the other lines.
    if job.command is not None and job.carriage_return is not None:
        line, column = job.carriage_return
        yield Diagnostic(
            W104,
            line,
            column,
            "carriage return at the end of the line (DOS line ending): cron keeps it at the "
            "end of the command",
        )
