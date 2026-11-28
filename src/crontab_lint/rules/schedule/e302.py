"""E302: unknown or unsupported @special schedule."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import SPECIAL_SCHEDULES
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

E302 = register(Check("E302", "unknown or unsupported @special schedule"))


@E302.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    special = job.special
    if special is None:
        return
    name = special.text[1:]
    if name not in SPECIAL_SCHEDULES:
        message = f"unknown special schedule {special.text!r}"
    elif name not in dialect.specials:
        message = f"{special.text} is not supported by {dialect.name}"
    else:
        return
    yield Diagnostic(E302, job.line, special.start + 1, message)
