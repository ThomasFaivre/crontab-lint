"""E102: missing newline at end of file."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Crontab

E102 = register(Check("E102", "missing newline at end of file"))


@E102.reads(Crontab)
def _check(crontab: Crontab, context: Context) -> Iterator[Diagnostic]:
    if crontab.missing_newline and context.dialect.final_newline:
        last = crontab.lines[-1]
        yield Diagnostic(E102, len(crontab.lines), len(last) + 1, "missing newline at end of file")
