"""W901: disable directive that suppresses nothing."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.directives import UnusedDisable
from crontab_lint.rules import ParseRule, register

W901 = register(ParseRule("W901", "disable directive that suppresses nothing"))


@W901.reads(UnusedDisable)
def _unused(unused: UnusedDisable) -> Iterator[Diagnostic]:
    operation = unused.operation
    message = f"unused disable: {operation.selector!r} suppresses nothing"
    yield Diagnostic(W901, operation.line, operation.column, message)
