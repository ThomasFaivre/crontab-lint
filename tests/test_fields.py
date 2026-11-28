from typing import NamedTuple

import pytest

from crontab_lint.dialects import BUSYBOX, CRONIE, VIXIE, Dialect
from crontab_lint.fields import (
    DAY_OF_MONTH,
    DAY_OF_WEEK,
    HOUR,
    MINUTE,
    MONTH,
    FieldSpec,
    FieldValues,
    parse_field,
)
from crontab_lint.rules import Context, run_checks


class FieldProblem(NamedTuple):
    offset: int
    code: str
    message: str


def check_field(text: str, spec: FieldSpec, dialect: Dialect) -> list[FieldProblem]:
    """Return the parse errors and the problems that the checks find in a field."""
    field = parse_field(text, spec, dialect)
    found = [*field.diagnostics, *run_checks(field, Context(dialect, system=False))]
    found.sort(key=lambda d: (d.column, d.code))
    return [FieldProblem(d.column - 1, d.code, d.message) for d in found]


def parse_values(text: str, spec: FieldSpec, dialect: Dialect) -> FieldValues | None:
    return parse_field(text, spec, dialect).values


@pytest.mark.parametrize(
    ("text", "spec"),
    [
        ("*", MINUTE),
        ("0", MINUTE),
        ("59", MINUTE),
        ("00", MINUTE),
        ("0,15,30,45", MINUTE),
        ("*/15", MINUTE),
        ("0-50/10", MINUTE),
        ("1-5,10-15/2,*/20", MINUTE),
        ("23", HOUR),
        ("9-17", HOUR),
        ("1", DAY_OF_MONTH),
        ("31", DAY_OF_MONTH),
        ("1-31/2", DAY_OF_MONTH),
        ("12", MONTH),
        ("jan", MONTH),
        ("DEC", MONTH),
        ("Jun", MONTH),
        ("jan-mar", MONTH),
        ("jan,jul", MONTH),
        ("feb-dec/3", MONTH),
        ("0", DAY_OF_WEEK),
        ("7", DAY_OF_WEEK),
        ("sun", DAY_OF_WEEK),
        ("mon-fri", DAY_OF_WEEK),
        ("1-5", DAY_OF_WEEK),
        ("sat,sun", DAY_OF_WEEK),
    ],
)
def test_valid(text: str, spec: FieldSpec) -> None:
    assert check_field(text, spec, VIXIE) == []


@pytest.mark.parametrize(
    ("text", "spec", "expected"),
    [
        # E303: not a number or known name
        ("x", MINUTE, FieldProblem(0, "E303", "invalid minute value 'x'")),
        ("-1", MINUTE, FieldProblem(0, "E303", "invalid minute value ''")),
        ("1-", MINUTE, FieldProblem(2, "E303", "invalid minute value ''")),
        ("1-2-3", MINUTE, FieldProblem(2, "E303", "invalid minute value '2-3'")),
        ("**", MINUTE, FieldProblem(0, "E303", "invalid minute value '**'")),
        ("*-5", MINUTE, FieldProblem(0, "E303", "invalid minute value '*'")),
        ("1.5", MINUTE, FieldProblem(0, "E303", "invalid minute value '1.5'")),
        # An Arabic-Indic 3: Python reads it as a digit, cron does not.
        ("\u0663", MINUTE, FieldProblem(0, "E303", "invalid minute value '\u0663'")),
        ("jan", MINUTE, FieldProblem(0, "E303", "invalid minute value 'jan'")),
        ("mon", MONTH, FieldProblem(0, "E303", "invalid month value 'mon'")),
        ("january", MONTH, FieldProblem(0, "E303", "invalid month value 'january'")),
        ("", MINUTE, FieldProblem(0, "E303", "empty element in minute list")),
        ("1,", MINUTE, FieldProblem(2, "E303", "empty element in minute list")),
        ("1,,2", HOUR, FieldProblem(2, "E303", "empty element in hour list")),
        # E304: out of range
        ("60", MINUTE, FieldProblem(0, "E304", "minute value 60 out of range 0-59")),
        ("24", HOUR, FieldProblem(0, "E304", "hour value 24 out of range 0-23")),
        (
            "0",
            DAY_OF_MONTH,
            FieldProblem(0, "E304", "day-of-month value 0 out of range 1-31"),
        ),
        (
            "32",
            DAY_OF_MONTH,
            FieldProblem(0, "E304", "day-of-month value 32 out of range 1-31"),
        ),
        ("13", MONTH, FieldProblem(0, "E304", "month value 13 out of range 1-12")),
        (
            "8",
            DAY_OF_WEEK,
            FieldProblem(0, "E304", "day-of-week value 8 out of range 0-7"),
        ),
        ("1-60", MINUTE, FieldProblem(2, "E304", "minute value 60 out of range 0-59")),
        ("1,99", MINUTE, FieldProblem(2, "E304", "minute value 99 out of range 0-59")),
        # W306: reversed range
        (
            "5-1",
            MINUTE,
            FieldProblem(
                0,
                "W306",
                "minute range '5-1' is reversed: vixie accepts it, but it matches nothing",
            ),
        ),
        (
            "fri-mon",
            DAY_OF_WEEK,
            FieldProblem(
                0,
                "W306",
                "day-of-week range 'fri-mon' is reversed: vixie accepts it, but it matches nothing",
            ),
        ),
        # E307: bad step
        ("*/0", MINUTE, FieldProblem(2, "E307", "step must be greater than 0")),
        ("*/", MINUTE, FieldProblem(2, "E307", "invalid step ''")),
        ("*/x", MINUTE, FieldProblem(2, "E307", "invalid step 'x'")),
        ("*/2/3", MINUTE, FieldProblem(2, "E307", "invalid step '2/3'")),
        ("1-10/-1", MINUTE, FieldProblem(5, "E307", "invalid step '-1'")),
        (
            "5/10",
            MINUTE,
            FieldProblem(0, "E307", "step '5/10' needs a range or '*' (e.g. '5-59/10')"),
        ),
    ],
)
def test_invalid(text: str, spec: FieldSpec, expected: FieldProblem) -> None:
    assert check_field(text, spec, VIXIE) == [expected]


def test_reports_every_invalid_list_element() -> None:
    assert check_field("60,1,x", MINUTE, VIXIE) == [
        FieldProblem(0, "E304", "minute value 60 out of range 0-59"),
        FieldProblem(5, "E303", "invalid minute value 'x'"),
    ]


@pytest.mark.parametrize(
    ("text", "spec", "expected"),
    [
        ("*", HOUR, set(range(24))),
        ("*/20", MINUTE, {0, 20, 40}),
        ("1-10/3", MINUTE, {1, 4, 7, 10}),
        ("1,3,1", MINUTE, {1, 3}),
        ("30,1-2", DAY_OF_MONTH, {1, 2, 30}),
        ("feb", MONTH, {2}),
        ("apr-jun", MONTH, {4, 5, 6}),
        ("sun,7", DAY_OF_WEEK, {0, 7}),
    ],
)
def test_parse_values(text: str, spec: FieldSpec, expected: set[int]) -> None:
    assert parse_values(text, spec, VIXIE) == FieldValues(frozenset(expected))


def test_parse_values_random() -> None:
    assert parse_values("5,1~3,10~11", MINUTE, CRONIE) == FieldValues(
        frozenset({5}), (frozenset({1, 2, 3}), frozenset({10, 11}))
    )


def test_invalid_random_range_start() -> None:
    expected = [FieldProblem(0, "E303", "invalid minute value 'x'")]
    assert check_field("x~30", MINUTE, CRONIE) == expected


def test_parse_values_invalid() -> None:
    assert parse_values("1,x", MINUTE, VIXIE) is None


class TestStepWarnings:
    @pytest.mark.parametrize(
        ("text", "spec", "offset", "message"),
        [
            ("*/1", MINUTE, 2, "useless step: '*/1' is the same as '*'"),
            ("1-5/1", HOUR, 4, "useless step: '1-5/1' is the same as '1-5'"),
            (
                "mon-fri/1",
                DAY_OF_WEEK,
                8,
                "useless step: 'mon-fri/1' is the same as 'mon-fri'",
            ),
            ("30,1-5/1", MINUTE, 7, "useless step: '1-5/1' is the same as '1-5'"),
        ],
    )
    def test_useless(self, text: str, spec: FieldSpec, offset: int, message: str) -> None:
        assert check_field(text, spec, VIXIE) == [FieldProblem(offset, "S301", message)]

    @pytest.mark.parametrize(
        ("text", "spec", "offset", "message"),
        [
            (
                "*/60",
                MINUTE,
                2,
                "step 60 is too large for '*' (60 values): '*/60' only matches 0",
            ),
            (
                "*/99",
                MINUTE,
                2,
                "step 99 is too large for '*' (60 values): '*/99' only matches 0",
            ),
            (
                "*/24",
                HOUR,
                2,
                "step 24 is too large for '*' (24 values): '*/24' only matches 0",
            ),
            (
                "*/31",
                DAY_OF_MONTH,
                2,
                "step 31 is too large for '*' (31 values): '*/31' only matches 1",
            ),
            (
                "10-20/11",
                MINUTE,
                6,
                "step 11 is too large for '10-20' (11 values): '10-20/11' only matches 10",
            ),
            (
                "jan-mar/3",
                MONTH,
                8,
                "step 3 is too large for 'jan-mar' (3 values): 'jan-mar/3' only matches 1",
            ),
        ],
    )
    def test_too_large(self, text: str, spec: FieldSpec, offset: int, message: str) -> None:
        assert check_field(text, spec, VIXIE) == [FieldProblem(offset, "W305", message)]

    @pytest.mark.parametrize(
        ("text", "spec"),
        [
            ("*/59", MINUTE),
            ("*/30", MINUTE),
            ("*/23", HOUR),
            ("10-20/10", MINUTE),
            ("jan-mar/2", MONTH),
            ("*/2", DAY_OF_MONTH),
        ],
    )
    def test_ok(self, text: str, spec: FieldSpec) -> None:
        assert check_field(text, spec, VIXIE) == []

    def test_values(self) -> None:
        assert parse_values("*/1", MINUTE, VIXIE) == FieldValues(frozenset(range(60)))
        assert parse_values("*/60", MINUTE, VIXIE) == FieldValues(frozenset({0}))
        assert parse_values("10-20/15", MINUTE, VIXIE) == FieldValues(frozenset({10}))


class TestStyle:
    @pytest.mark.parametrize(
        ("text", "offset", "message"),
        [
            ("*/7", 2, "'*/7' only matches Sunday (0 and 7): write '0'"),
            ("0-7/7", 4, "'0-7/7' only matches Sunday (0 and 7): write '0'"),
            ("sun-7/7", 6, "'sun-7/7' only matches Sunday (0 and 7): write '0'"),
        ],
    )
    def test_sunday_step(self, text: str, offset: int, message: str) -> None:
        assert check_field(text, DAY_OF_WEEK, VIXIE) == [FieldProblem(offset, "S302", message)]

    @pytest.mark.parametrize("text", ["*/6", "1-7/6", "*/3"])
    def test_other_day_of_week_steps(self, text: str) -> None:
        assert check_field(text, DAY_OF_WEEK, VIXIE) == []

    def test_sunday_step_without_7(self) -> None:
        # With days 0-6, */7 only matches 0: the step is too large.
        assert [p.code for p in check_field("*/7", DAY_OF_WEEK, BUSYBOX)] == ["W305"]

    @pytest.mark.parametrize(
        ("text", "spec", "message"),
        [
            ("0-59", MINUTE, "'0-59' is the whole minute range: write '*'"),
            ("0-23/2", HOUR, "'0-23' is the whole hour range: write '*/2'"),
            ("1-12", MONTH, "'1-12' is the whole month range: write '*'"),
            ("jan-dec", MONTH, "'jan-dec' is the whole month range: write '*'"),
        ],
    )
    def test_whole_range(self, text: str, spec: FieldSpec, message: str) -> None:
        assert check_field(text, spec, VIXIE) == [FieldProblem(0, "S303", message)]

    @pytest.mark.parametrize(
        ("text", "spec"),
        [
            # '*' is not the same in the day fields: see W301.
            ("1-31", DAY_OF_MONTH),
            ("0-7", DAY_OF_WEEK),
            ("0-6", DAY_OF_WEEK),
            ("sun-sat", DAY_OF_WEEK),
            ("0-58", MINUTE),
            ("1-59", MINUTE),
        ],
    )
    def test_not_whole_range(self, text: str, spec: FieldSpec) -> None:
        assert check_field(text, spec, VIXIE) == []

    @pytest.mark.parametrize(
        ("text", "offset", "message"),
        [
            ("5-5", 0, "single-value range '5-5': write '5'"),
            ("1,5-5", 2, "single-value range '5-5': write '5'"),
        ],
    )
    def test_single_value_range(self, text: str, offset: int, message: str) -> None:
        assert check_field(text, MINUTE, VIXIE) == [FieldProblem(offset, "S304", message)]

    def test_single_value_range_with_step(self) -> None:
        assert [p.code for p in check_field("5-5/2", MINUTE, VIXIE)] == [
            "S304",
            "W305",
        ]

    @pytest.mark.parametrize(
        ("text", "offsets"),
        [
            ("1,1", [2]),
            ("1,2,1", [4]),
            ("1-5,3", [4]),
            ("3,1-5", [0]),
            ("1,1,1-5,3", [0, 2, 8]),
            ("*/10,20", [5]),
            ("0-30,20-40,30-59,25", [5, 17]),
            ("1-10,5-15", []),
            ("1,2,3", []),
        ],
    )
    def test_redundant_element(self, text: str, offsets: list[int]) -> None:
        problems = check_field(text, MINUTE, VIXIE)
        assert [(p.offset, p.code) for p in problems] == [(o, "S305") for o in offsets]

    def test_redundant_element_message(self) -> None:
        assert check_field("1-5,3", MINUTE, VIXIE) == [
            FieldProblem(4, "S305", "'3' is already covered by the rest of the list")
        ]

    @pytest.mark.parametrize(
        ("text", "spec", "offsets"),
        [
            # Removing the item would make the field start with '*' or not,
            # which changes how the two day fields combine.
            ("5,*", DAY_OF_MONTH, []),
            ("5,*/2", DAY_OF_MONTH, []),
            ("*,1-31", DAY_OF_MONTH, [2]),
            ("1-31,*", DAY_OF_MONTH, []),
            ("1,*", DAY_OF_WEEK, []),
            ("*,5", DAY_OF_MONTH, [2]),
            ("1-5,3", DAY_OF_MONTH, [4]),
            ("3,1-5", DAY_OF_WEEK, [0]),
            ("5,*", HOUR, [0]),
        ],
    )
    def test_redundant_element_in_day_fields(
        self, text: str, spec: FieldSpec, offsets: list[int]
    ) -> None:
        problems = check_field(text, spec, VIXIE)
        assert [(p.offset, p.code) for p in problems] == [(o, "S305") for o in offsets]

    def test_random_elements_are_not_compared(self) -> None:
        # The random value is picked when cron loads the crontab.
        assert check_field("0~30,15", MINUTE, CRONIE) == []
        assert check_field("15,0~30", MINUTE, CRONIE) == []
