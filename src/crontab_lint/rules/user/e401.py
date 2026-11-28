"""E401: the dialect has no system crontabs."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Crontab

E401 = register(Check("E401", "the dialect has no system crontabs"))


@E401.reads(Crontab)
def _check(_crontab: Crontab, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    if context.system and not dialect.system:
        yield Diagnostic(E401, 1, 1, f"{dialect.name} has no system crontabs (with a user field)")
