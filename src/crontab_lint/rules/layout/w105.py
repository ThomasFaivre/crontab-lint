"""W105: DOS line endings: the first line ending with a carriage return."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Crontab

W105 = register(Check("W105", "DOS line endings: the first line ending with a carriage return"))


@W105.reads(Crontab)
def _check(crontab: Crontab, _context: Context) -> Iterator[Diagnostic]:
    # Reported once: E103 and W104 tell the lines where the CR matters.
    for lineno, line in enumerate(crontab.lines, 1):
        if line.endswith("\r"):
            yield Diagnostic(
                W105,
                lineno,
                len(line),
                "carriage return at the end of the line (DOS line ending): use Unix line endings",
            )
            return
