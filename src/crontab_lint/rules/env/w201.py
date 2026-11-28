"""W201: jobs are defined but MAILTO is never set."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.rules.env._mail import first_mailto
from crontab_lint.syntax import Crontab, Job

W201 = register(Check("W201", "jobs are defined but MAILTO is never set"))


@W201.reads(Crontab)
def _check(crontab: Crontab, context: Context) -> Iterator[Diagnostic]:
    dialect = context.dialect
    job = next((entry for entry in crontab.entries if isinstance(entry, Job)), None)
    if job is None or not dialect.environment or first_mailto(crontab) is not None:
        return
    if dialect.mails_by_default:
        consequence = "job output is mailed to the crontab owner"
    else:
        consequence = f"{dialect.name} does not mail job output"
    yield Diagnostic(W201, job.line, 1, f"MAILTO is not set: {consequence}")
