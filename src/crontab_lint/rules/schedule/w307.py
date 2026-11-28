"""W307: '~' ends the field: the dialect ignores the rest of it."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import Field
from crontab_lint.rules import Check, Context, register

W307 = register(Check("W307", "'~' ends the field: the dialect ignores the rest of it"))


@W307.reads(Field)
def _check(field: Field, context: Context) -> Iterator[Diagnostic]:
    if field.cut is not None:
        yield Diagnostic(
            W307,
            field.line,
            field.column(field.cut),
            f"{context.dialect.name} ignores the {field.spec.name} field from '~' on: "
            f"{field.text!r} is read as {field.text[: field.cut]!r}",
        )
