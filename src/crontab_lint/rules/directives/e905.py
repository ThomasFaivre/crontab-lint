"""E905: duplicated dialect directive."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import DIALECTS
from crontab_lint.directives import DialectSyntax
from crontab_lint.rules import ParseRule, register

E905 = register(ParseRule("E905", "duplicated dialect directive"))


@E905.reads(DialectSyntax)
def _dialect(dialect: DialectSyntax) -> Iterator[Diagnostic]:
    name, current = dialect.name, dialect.current
    # E903 reports an unknown dialect.
    if current is None or name not in DIALECTS:
        return
    if name == current:
        message = f"dialect {name!r} already set on line {dialect.current_line}"
    else:
        message = f"dialect {name!r} conflicts with {current!r} set on line {dialect.current_line}"
    yield Diagnostic(E905, dialect.line, dialect.column, message)
