"""Parsing of the five crontab time fields.

The parser reads a field as the dialect does. At each part of an item, it
asks the parse rules whether the dialect can read it: ``60`` in the minute
field is an error. The other rules on fields are checks, which read the parsed
items.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import Dialect, ReversedRange
from crontab_lint.rules import CheckNode, ParseNode, check_syntax, has_error

_MONTH_NAMES = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
_DAY_NAMES = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Description of a time field: its name, bounds and symbolic names."""

    name: str
    """The name, such as ``day-of-month``."""
    minimum: int
    """The lowest value."""
    maximum: int
    """The highest value in any dialect: ``maximum()`` gives it for one."""
    names: Mapping[str, int] = field(default_factory=dict[str, int])
    """The value of each name, such as ``jan``, in lowercase."""


MINUTE = FieldSpec("minute", 0, 59)
HOUR = FieldSpec("hour", 0, 23)
DAY_OF_MONTH = FieldSpec("day-of-month", 1, 31)
MONTH = FieldSpec("month", 1, 12, {n: i for i, n in enumerate(_MONTH_NAMES, 1)})
DAY_OF_WEEK = FieldSpec("day-of-week", 0, 7, {n: i for i, n in enumerate(_DAY_NAMES)})

TIME_FIELDS = (MINUTE, HOUR, DAY_OF_MONTH, MONTH, DAY_OF_WEEK)


def maximum(spec: FieldSpec, dialect: Dialect) -> int:
    """Return the highest value of a field in a dialect: 6 or 7 for the days of the week."""
    if spec is DAY_OF_WEEK and not dialect.sunday_is_7:
        return 6
    return spec.maximum


@dataclass(frozen=True, slots=True)
class Item:
    """A valid item of a time field list, as the dialect reads it."""

    offset: int
    """0-based offset of the item in the field."""
    text: str
    """The item as written, such as ``1-10/2``."""
    low: int | None
    """For a range with ``-``, its first value, else ``None``."""
    high: int | None
    """For a range with ``-``, its last value, else ``None``."""
    step: int | None
    """The step after ``/``, or ``None`` without one."""
    span: tuple[int, ...]
    """The values before the step is applied."""
    values: tuple[int, ...]
    """The values the item matches."""
    random: bool = False
    """The item is a random range, such as ``0~30``: cron picks one of its
    values when it loads the crontab."""
    reversed: bool = False
    """The item is a range from a higher to a lower value, which the dialect
    wraps around or reads as matching nothing."""
    from_zero: bool = False
    """The item is a day-of-month step that the dialect counts from day 0."""

    @property
    def base(self) -> str:
        """The item without its step, such as ``1-10`` for ``1-10/2``."""
        return self.text.partition("/")[0]

    @property
    def step_offset(self) -> int:
        """0-based offset of the step in the field, after the ``/``."""
        return self.offset + len(self.base) + 1


@dataclass(frozen=True, slots=True)
class FieldValues:
    """Values matched by a time field."""

    fixed: frozenset[int]
    """Values matched by the items that are not random."""
    random: tuple[frozenset[int], ...] = ()
    """For each random range (``0~30``), the values it may pick. Cron picks
    one of them when it loads the crontab."""


@dataclass(frozen=True, slots=True)
class Field(CheckNode):
    """A time field of a job."""

    spec: FieldSpec
    """Which time field it is."""
    text: str
    """The field as written."""
    line: int
    """Line of the job."""
    start: int
    """0-based offset of the field in the line."""
    cut: int | None
    """Offset of the ``~`` at which the dialect stops reading the field, if
    any."""
    items: tuple[Item, ...]
    """The items the dialect can read, in order."""
    values: FieldValues | None
    """The values the field matches, or ``None`` if some items cannot be
    read."""
    diagnostics: tuple[Diagnostic, ...]
    """What the parse rules find in the items, such as an item that the
    dialect cannot read."""

    def column(self, offset: int) -> int:
        """Return the 1-based column in the line of an offset in the field."""
        return self.start + offset + 1


@dataclass(frozen=True, slots=True)
class ItemSyntax(ParseNode):
    """An item of a field list, before the parser reads it."""

    spec: FieldSpec
    """Which time field it is."""
    dialect: Dialect
    """The cron implementation."""
    text: str
    """The item as written, such as ``1-10/2``."""
    line: int
    """Line of the job."""
    column: int
    """1-based column of the item."""

    @property
    def base(self) -> str:
        """The item without its step, such as ``1-10`` for ``1-10/2``."""
        return self.text.partition("/")[0]


@dataclass(frozen=True, slots=True)
class StepSyntax(ParseNode):
    """The step of an item, after ``/``."""

    text: str
    """The step as written, after ``/``."""
    line: int
    """Line of the job."""
    column: int
    """1-based column of the step."""


@dataclass(frozen=True, slots=True)
class ValueSyntax(ParseNode):
    """A value of an item, as a number or a name."""

    spec: FieldSpec
    """Which time field it is."""
    dialect: Dialect
    """The cron implementation."""
    text: str
    """The value as written, such as ``5`` or ``mon``."""
    line: int
    """Line of the job."""
    column: int
    """1-based column of the value."""


@dataclass(frozen=True, slots=True)
class RandomSyntax(ParseNode):
    """A random range, such as ``0~30``, with its values read."""

    spec: FieldSpec
    """Which time field it is."""
    text: str
    """The range as written, such as ``0~30``."""
    low: int
    """The first value, or the lowest of the field without one."""
    high: int
    """The last value, or the highest of the field without one."""
    line: int
    """Line of the job."""
    column: int
    """1-based column of the range."""


@dataclass(frozen=True, slots=True)
class SteppedValueSyntax(ParseNode):
    """A single value with a step, such as ``5/10``, with both read."""

    spec: FieldSpec
    """Which time field it is."""
    dialect: Dialect
    """The cron implementation."""
    text: str
    """The item as written, such as ``5/10``."""
    base: str
    """The value as written, before the step."""
    step: int
    """The step, after ``/``."""
    line: int
    """Line of the job."""
    column: int
    """1-based column of the item."""


def parse_field(
    text: str, spec: FieldSpec, dialect: Dialect, *, line: int = 1, start: int = 0
) -> Field:
    """Parse a time field as the dialect reads it.

    Args:
        text: The field, as written in the crontab.
        spec: Which time field it is.
        dialect: The cron implementation.
        line: Line of the job.
        start: 0-based offset of the field in the line.

    Returns:
        The field, with its items and the errors in it.
    """
    cut = None
    read = text
    if dialect.tilde_ends_field and "~" in text:
        index = text.index("~")
        # Without a valid start, as in '~30' or '1,~30', cron rejects the field.
        if index > 0 and text[index - 1] not in ",-/":
            cut = index
            read = text[:index]
    parser = _ItemParser(spec, dialect, line, start)
    items: list[Item] = []
    offset = 0
    for item_text in read.split(","):
        item = parser.parse(item_text, offset)
        if item is not None:
            items.append(item)
        offset += len(item_text) + 1
    diagnostics = parser.diagnostics
    values = None
    if not has_error(diagnostics):
        fixed = frozenset(v for item in items if not item.random for v in item.values)
        random = tuple(frozenset(item.values) for item in items if item.random)
        values = FieldValues(fixed, random)
    return Field(spec, text, line, start, cut, tuple(items), values, tuple(diagnostics))


def restricts_days(text: str, values: FieldValues, spec: FieldSpec, dialect: Dialect) -> bool:
    """Tell whether a valid day field restricts the days the job runs on.

    If both day fields do, the job runs when either one matches. If only one
    does, the job runs when it matches.

    Args:
        text: The field, as written in the crontab.
        values: The values it matches.
        spec: Which day field it is.
        dialect: The cron implementation.

    Returns:
        Whether the field restricts the days.
    """
    if not dialect.day_fields_by_values:
        return not text.startswith("*")
    every_value = range(spec.minimum, maximum(spec, dialect) + 1)
    if not values.fixed.issuperset(every_value):
        return True
    return spec is DAY_OF_MONTH and not any(map(sets_day_zero, text.split(",")))


def sets_day_zero(item: str) -> bool:
    """Tell whether a day-of-month item sets entry 0 of the array of the days.

    See ``Dialect.day_fields_by_values``: only '*' and a range wrapping around
    through 31 set entry 0, which no date matches.

    Args:
        item: An item of a valid day-of-month field, such as ``1-5/2``.

    Returns:
        Whether the item sets entry 0.
    """
    base = item.partition("/")[0]
    low, dash, high = base.partition("-")
    return base == "*" or (dash != "" and int(low) > int(high))


class _ItemParser:
    """Parser of list items.

    Grammar: ``("*" | value | value "-" value) ("/" step)? | [value] "~" [value]``.
    """

    def __init__(self, spec: FieldSpec, dialect: Dialect, line: int, start: int) -> None:
        self.spec = spec
        self.dialect = dialect
        self.line = line
        self.start = start
        self.maximum = maximum(spec, dialect)
        self.diagnostics: list[Diagnostic] = []

    def readable(self, node: ParseNode) -> bool:
        """Record what the parse rules find in a node, and tell if it has no error."""
        found = check_syntax(node)
        self.diagnostics += found
        return not has_error(found)

    def parse(self, text: str, offset: int) -> Item | None:
        spec = self.spec
        column = self.start + offset + 1
        if not self.readable(ItemSyntax(spec, self.dialect, text, self.line, column)):
            return None
        # The parse rules of the item reject a random range with a step.
        if "~" in text and "/" not in text:
            return self.parse_random(text, offset, column)
        base, slash, step_text = text.partition("/")
        step = None
        if slash:
            if not self.readable(StepSyntax(step_text, self.line, column + len(base) + 1)):
                return None
            step = int(step_text)

        if base == "*":
            return self.parse_star(text, offset, step)
        if "-" in base:
            return self.parse_range(text, base, offset, column, step)
        return self.parse_single(text, base, offset, column, step)

    def parse_single(
        self, text: str, base: str, offset: int, column: int, step: int | None
    ) -> Item | None:
        value = self.parse_value(base, column)
        if value is None:
            return None
        if step is not None:
            # No dialect reads it: the parse rules tell why.
            self.readable(
                SteppedValueSyntax(self.spec, self.dialect, text, base, step, self.line, column)
            )
            return None
        return Item(offset, text, None, None, None, (value,), (value,))

    def parse_star(self, text: str, offset: int, step: int | None) -> Item:
        spec = self.spec
        if step is not None and spec is DAY_OF_MONTH and self.dialect.dom_step_from_zero:
            # Index 0 matches no day.
            days = tuple(range(0, spec.maximum + 1, step)[1:])
            return Item(offset, text, None, None, step, days, days, from_zero=True)
        span = tuple(range(spec.minimum, self.maximum + 1))
        return Item(offset, text, None, None, step, span, _stepped(span, step))

    def parse_range(
        self, text: str, base: str, offset: int, column: int, step: int | None
    ) -> Item | None:
        spec = self.spec
        low_text, _, high_text = base.partition("-")
        low = self.parse_value(low_text, column)
        if low is None:
            return None
        high = self.parse_value(high_text, column + len(low_text) + 1)
        if high is None:
            return None
        reversed_ = low > high
        if not reversed_:
            span = tuple(range(low, high + 1))
        elif self.dialect.range_to_sunday and spec is DAY_OF_WEEK and high == 0:
            span = tuple(range(low, 8))
            reversed_ = False
        elif self.dialect.reversed_range is ReversedRange.WRAP:
            span = (*range(low, self.maximum + 1), *range(spec.minimum, high + 1))
        else:
            span = ()
        values = _stepped(span, step)
        return Item(offset, text, low, high, step, span, values, reversed=reversed_)

    def parse_random(self, text: str, offset: int, column: int) -> Item | None:
        low_text, _, high_text = text.partition("~")
        low = self.parse_value(low_text, column) if low_text else self.spec.minimum
        if low is None:
            return None
        high_column = column + len(low_text) + 1
        high = self.parse_value(high_text, high_column) if high_text else self.maximum
        if high is None:
            return None
        if not self.readable(RandomSyntax(self.spec, text, low, high, self.line, column)):
            return None
        values = tuple(range(low, high + 1))
        return Item(offset, text, None, None, None, values, values, random=True)

    def parse_value(self, text: str, column: int) -> int | None:
        if not self.readable(ValueSyntax(self.spec, self.dialect, text, self.line, column)):
            return None
        return int(text) if is_number(text) else self.spec.names[text.lower()]


def _stepped(span: tuple[int, ...], step: int | None) -> tuple[int, ...]:
    return span if step is None else span[::step]


def is_number(text: str) -> bool:
    """Tell whether a value is a number, as cron reads it."""
    # str.isdecimal() alone would accept non-ASCII digits, which cron rejects.
    return text.isascii() and text.isdecimal()
