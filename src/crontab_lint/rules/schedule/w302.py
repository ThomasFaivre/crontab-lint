"""W302: the date never occurs (e.g. February 30th): the job never runs."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import DAY_OF_MONTH, DAY_OF_WEEK, restricts_days
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.schedule._days import schedule_values
from crontab_lint.syntax import Job

W302 = register(Check("W302", "the date never occurs (e.g. February 30th): the job never runs"))

# Longest possible month, February counted with its leap day.
_DAYS_IN_MONTH = {2: 29, 4: 30, 6: 30, 9: 30, 11: 30}


def _length(month: int) -> int:
    return _DAYS_IN_MONTH.get(month, 31)


@W302.reads(Job)
def _check(job: Job, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    values = schedule_values(job)
    if values is None:
        return
    dom, month, dow = job.fields[2], job.fields[3], job.fields[4]
    days, months = values[2], values[3]
    # The date only matters if the day of the week does not match as well.
    if not restricts_days(dom.text, days, DAY_OF_MONTH, dialect) or restricts_days(
        dow.text, values[4], DAY_OF_WEEK, dialect
    ):
        return
    all_days = days.fixed.union(*days.random)
    all_months = months.fixed.union(*months.random)
    if not all_days:
        return  # A step from day 0 may match no day at all.
    if all(min(all_days) > _length(m) for m in all_months):
        yield Diagnostic(
            W302,
            job.line,
            dom.start + 1,
            f"the job never runs: day {dom.text} does not exist in month {month.text}",
        )
        return
    # The worst picks: the latest days and the shortest months.
    first_day = min(days.fixed | {max(r) for r in days.random})
    picked = months.fixed | {min(r, key=_length) for r in months.random}
    if all(first_day > _length(m) for m in picked):
        yield Diagnostic(
            W302,
            job.line,
            dom.start + 1,
            f"the job may never run: {dialect.name} picks the random values when it loads "
            f"the crontab, and day {dom.text} may not exist in month {month.text}",
        )
