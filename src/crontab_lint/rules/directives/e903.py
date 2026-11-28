"""E903: unknown dialect in directive."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import DIALECTS
from crontab_lint.directives import DialectSyntax
from crontab_lint.rules import ParseRule, register

E903 = register(ParseRule("E903", "unknown dialect in directive"))


@E903.reads(DialectSyntax)
def _dialect(dialect: DialectSyntax) -> Iterator[Diagnostic]:
    if dialect.name not in DIALECTS:
        message = f"unknown dialect {dialect.name!r} (expected one of: {', '.join(DIALECTS)})"
        yield Diagnostic(E903, dialect.line, dialect.column, message)
