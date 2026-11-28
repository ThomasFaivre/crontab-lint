"""W102: too many entries: the dialect ignores the ones after the limit."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Crontab, Statement

W102 = register(Check("W102", "too many entries: the dialect ignores the ones after the limit"))


@W102.reads(Crontab)
def _check(crontab: Crontab, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    limit = dialect.max_entries
    statements = [entry for entry in crontab.entries if isinstance(entry, Statement)]
    if limit is not None and len(statements) > limit:
        yield Diagnostic(
            W102,
            statements[limit].line,
            1,
            f"{dialect.name} reads at most {limit} entries (unless the crontab belongs to "
            "root): this entry and all the following ones are ignored",
        )
