"""W202: MAILTO is set only after the first job, which does not get it."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.env._mail import first_mailto
from crontab_lint.syntax import Crontab, Job

W202 = register(Check("W202", "MAILTO is set only after the first job, which does not get it"))


@W202.reads(Crontab)
def _check(crontab: Crontab, context: Context) -> Iterator[Diagnostic]:
    job = next((entry for entry in crontab.entries if isinstance(entry, Job)), None)
    mailto = first_mailto(crontab)
    if job is None or mailto is None or not context.dialect.environment:
        return
    if mailto.line > job.line:
        yield Diagnostic(
            W202,
            mailto.line,
            1,
            f"MAILTO is only set after the first job (line {job.line}): jobs above this "
            "line do not use it",
        )
