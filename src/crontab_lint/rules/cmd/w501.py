"""W501: unescaped '%' in command: the rest of the line is sent to stdin."""

import re
from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

W501 = register(Check("W501", "unescaped '%' in command: the rest of the line is sent to stdin"))

_UNESCAPED_PERCENT_RE = re.compile(r"(?<!\\)%")


@W501.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    command = job.command
    if command is None or not context.dialect.percent:
        return
    match = _UNESCAPED_PERCENT_RE.search(job.content, command.start)
    if match is not None:
        yield Diagnostic(
            W501,
            job.line,
            match.start() + 1,
            "unescaped '%' in command: cron turns it into a newline and sends the rest to "
            r"stdin (write '\%' for a literal percent)",
        )
