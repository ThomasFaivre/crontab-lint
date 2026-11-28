"""S305: list element already covered by the rest of the list."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import DAY_OF_MONTH, DAY_OF_WEEK, Field, sets_day_zero
from crontab_lint.rules import Check, Context, register

S305 = register(Check("S305", "list element already covered by the rest of the list"))


@S305.reads(Field)
def _check(field: Field, _context: Context) -> Iterator[Diagnostic]:
    spec = field.spec
    items = [item for item in field.items if not item.random]
    redundant: set[int] = set()
    # Backwards, so that the later of two duplicates is the one reported.
    for index in reversed(range(len(items))):
        item = items[index]
        values = set(item.values)
        others: set[int] = set()
        for other in range(len(items)):
            if other != index and other not in redundant:
                others.update(items[other].values)
        # Items matching nothing are reported by other rules.
        if not values or not values <= others:
            continue
        if spec in (DAY_OF_MONTH, DAY_OF_WEEK):
            # Whether the day fields restrict the days decides between AND and
            # OR matching (see restricts_days()): removing the item must not
            # change it. Removing it may also unset entry 0 (see sets_day_zero()).
            if item.text.startswith("*") or (spec is DAY_OF_MONTH and sets_day_zero(item.text)):
                continue
            if item.offset == 0:
                after = min(i for i in range(index + 1, len(items)) if i not in redundant)
                if items[after].text.startswith("*"):
                    continue
        redundant.add(index)
        yield Diagnostic(
            S305,
            field.line,
            field.column(item.offset),
            f"{item.text!r} is already covered by the rest of the list",
        )
