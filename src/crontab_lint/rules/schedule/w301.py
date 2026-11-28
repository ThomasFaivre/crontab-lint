"""W301: day-of-month and day-of-week both restricted: either one matches."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import DAY_OF_MONTH, DAY_OF_WEEK, restricts_days
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.schedule._days import schedule_values
from crontab_lint.syntax import Job

W301 = register(Check("W301", "day-of-month and day-of-week both restricted: either one matches"))


@W301.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    values = schedule_values(job)
    if values is None:
        return
    dom, dow = job.fields[2], job.fields[4]
    if restricts_days(dom.text, values[2], DAY_OF_MONTH, dialect) and restricts_days(
        dow.text, values[4], DAY_OF_WEEK, dialect
    ):
        yield Diagnostic(
            W301,
            job.line,
            dom.start + 1,
            "day-of-month and day-of-week are both restricted: the job runs when either "
            "matches, not both",
        )
