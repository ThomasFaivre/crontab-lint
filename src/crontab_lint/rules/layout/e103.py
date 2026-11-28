"""E103: line holding only a carriage return (DOS line ending)."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Blank

E103 = register(Check("E103", "line holding only a carriage return (DOS line ending)"))


@E103.reads(Blank)
def _check(blank: Blank, _context: Context) -> Iterator[Diagnostic]:
    if blank.carriage_return is not None:
        line, column = blank.carriage_return
        yield Diagnostic(
            E103,
            line,
            column,
            "line holding only a carriage return (DOS line ending): cron rejects the crontab",
        )
