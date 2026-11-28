"""E402: missing user field (system crontab)."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import ParseRule, register
from crontab_lint.syntax import UserSyntax

E402 = register(ParseRule("E402", "missing user field (system crontab)"))


@E402.reads(UserSyntax)
def _user(user: UserSyntax) -> Iterator[Diagnostic]:
    if not user.words:
        yield Diagnostic(E402, user.line, user.end, "missing user field (system crontab)")
