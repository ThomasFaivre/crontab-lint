"""E305: reversed random range, e.g. 30~0."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import RandomSyntax
from crontab_lint.rules import ParseRule, register

E305 = register(ParseRule("E305", "reversed random range, e.g. 30~0"))


@E305.reads(RandomSyntax)
def _random(random: RandomSyntax) -> Iterator[Diagnostic]:
    if random.low > random.high:
        message = f"{random.spec.name} random range {random.text!r} is reversed"
        yield Diagnostic(E305, random.line, random.column, message)
