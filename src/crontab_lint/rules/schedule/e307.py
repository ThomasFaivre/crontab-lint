"""E307: invalid step: not a positive number, or not after a range or *."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import ItemSyntax, SteppedValueSyntax, StepSyntax, is_number, maximum
from crontab_lint.rules import ParseRule, register

E307 = register(ParseRule("E307", "invalid step: not a positive number, or not after a range or *"))


@E307.reads(ItemSyntax)
def _item(item: ItemSyntax) -> Iterator[Diagnostic]:
    base = item.base
    # Without random ranges, E306 reports the '~'.
    if "~" in base and len(base) < len(item.text) and item.dialect.random:
        yield Diagnostic(
            E307, item.line, item.column + len(base), "a random range cannot have a step"
        )


@E307.reads(StepSyntax)
def _step(step: StepSyntax) -> Iterator[Diagnostic]:
    if not is_number(step.text):
        yield Diagnostic(E307, step.line, step.column, f"invalid step {step.text!r}")
    elif int(step.text) == 0:
        yield Diagnostic(E307, step.line, step.column, "step must be greater than 0")


@E307.reads(SteppedValueSyntax)
def _stepped_value(value: SteppedValueSyntax) -> Iterator[Diagnostic]:
    fix = f"{value.base}-{maximum(value.spec, value.dialect)}/{value.step}"
    message = f"step {value.text!r} needs a range or '*' (e.g. '{fix}')"
    yield Diagnostic(E307, value.line, value.column, message)
