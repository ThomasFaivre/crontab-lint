"""E403: invalid user name."""

import re
from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Job

E403 = register(Check("E403", "invalid user name"))

_USER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*\$?")


@E403.reads(Job)
def _check(job: Job, _context: Context) -> Iterator[Diagnostic]:
    user = job.user
    if user is not None and _USER_RE.fullmatch(user.text) is None:
        yield Diagnostic(E403, job.line, user.start + 1, f"invalid user name {user.text!r}")
