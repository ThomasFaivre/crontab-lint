"""N301: @special schedule supported or not depending on how cron was built."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

N301 = register(Check("N301", "@special schedule supported or not depending on how cron was built"))


@N301.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    special = job.special
    option = dialect.specials_option
    if special is not None and special.text[1:] in dialect.specials and option is not None:
        yield Diagnostic(
            N301,
            job.line,
            special.start + 1,
            f"{special.text} needs {dialect.name} built with {option}: check your build",
        )
