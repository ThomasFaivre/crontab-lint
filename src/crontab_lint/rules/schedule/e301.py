"""E301: fewer than 5 time fields."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import TIME_FIELDS
from crontab_lint.rules import ParseRule, register
from crontab_lint.syntax import ScheduleSyntax

E301 = register(ParseRule("E301", "fewer than 5 time fields"))


@E301.reads(ScheduleSyntax)
def _schedule(schedule: ScheduleSyntax) -> Iterator[Diagnostic]:
    words = schedule.words
    if len(words) < len(TIME_FIELDS):
        last = words[-1]
        yield Diagnostic(
            E301,
            schedule.line,
            last.start + len(last.text) + 1,
            f"expected {len(TIME_FIELDS)} time fields, found {len(words)}",
        )
