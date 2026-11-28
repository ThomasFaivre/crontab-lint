import pytest

from crontab_lint.dialects import BUSYBOX, CRONIE, POSIX, VIXIE
from crontab_lint.directives import (
    Operation,
    deciding_operation,
    parse_directives,
)
from crontab_lint.linter import Settings, lint
from helpers import issues, operations

# Without MAILTO, W201 on the first job, and W501 on the second.
JOBS = "0 0 * * * a\n0 0 * * * b %\n"


class TestDecidingOperation:
    @pytest.mark.parametrize(
        ("operations", "expected"),
        [
            ((), None),
            ((("W201", True),), 0),
            ((("W202", True),), None),
            ((("W2", True),), 0),
            ((("W", True),), 0),
            ((("E", True),), None),
            ((("W2", True), ("W201", False)), 1),
            ((("W201", False), ("W2", True)), 1),
            ((("W201", True), ("W201", False), ("W201", True)), 2),
            ((("W201", True), ("E3", True)), 0),
        ],
    )
    def test_last_match_wins(
        self, operations: tuple[tuple[str, bool], ...], expected: int | None
    ) -> None:
        ops = tuple(Operation(selector, disable) for selector, disable in operations)
        decision = deciding_operation("W201", ops)
        assert decision is (None if expected is None else ops[expected])


class TestDisable:
    def test_disable(self) -> None:
        assert issues(f"# crontab-lint: disable=W201\n{JOBS}", rules=()) == [(3, 13, "W501")]

    def test_applies_after_the_directive_only(self) -> None:
        assert issues(f"{JOBS}# crontab-lint: disable=W201,W501", rules=()) == [
            (1, 1, "W201"),
            (2, 13, "W501"),
            (3, 25, "W901"),
            (3, 30, "W901"),
        ]

    def test_several_codes(self) -> None:
        assert issues(f"# crontab-lint: disable=W201,W501\n{JOBS}", rules=()) == []

    def test_several_items(self) -> None:
        assert issues(f"# crontab-lint: disable=W201 disable=W501\n{JOBS}", rules=()) == []

    @pytest.mark.parametrize("prefix", ["W", "W2", "W20"])
    def test_prefix(self, prefix: str) -> None:
        assert issues(f"# crontab-lint: disable={prefix}\n{JOBS}", rules=()) == (
            [] if prefix == "W" else [(3, 13, "W501")]
        )

    def test_enable(self) -> None:
        text = f"# crontab-lint: disable=W501\n{JOBS}# crontab-lint: enable=W501\n{JOBS}"
        assert issues(text, rules=()) == [(2, 1, "W201"), (6, 13, "W501")]

    def test_enable_part_of_a_prefix(self) -> None:
        text = f"# crontab-lint: disable=W enable=W501\n{JOBS}"
        assert issues(text, rules=()) == [(3, 13, "W501")]

    def test_disable_next_line(self) -> None:
        text = "MAILTO=root\n# crontab-lint: disable-next-line=W501\n0 0 * * * b %\n0 0 * * * c %"
        assert issues(text, rules=()) == [(4, 13, "W501")]

    def test_disable_next_line_joined_lines(self) -> None:
        # BusyBox joins the lines: the error is on the second one.
        text = "MAILTO=root\n# crontab-lint: disable-next-line=E303\n0 0 * \\\n* foo cmd\n"
        assert lint(text, overrides=Settings(dialect=BUSYBOX)) == []

    def test_note(self) -> None:
        text = f"# crontab-lint: disable=W201 # legacy jobs, disable=W501\n{JOBS}"
        assert issues(text, rules=()) == [(3, 13, "W501")]

    def test_note_only(self) -> None:
        assert issues("# crontab-lint: #note", rules=()) == [(1, 16, "E901")]

    def test_disable_next_line_skips_nothing_else(self) -> None:
        text = "# crontab-lint: disable-next-line=W501\n\n0 0 * * * %"
        assert issues(text, rules=()) == [(1, 35, "W901"), (3, 1, "W201"), (3, 11, "W501")]

    def test_disable_next_line_then_enable(self) -> None:
        text = (
            "MAILTO=root\n# crontab-lint: disable=W501\n"
            "# crontab-lint: disable-next-line=E304\n61 0 * * * %\n0 0 * * * %"
        )
        assert issues(text, rules=()) == []

    def test_disable_errors(self) -> None:
        assert issues("MAILTO=root\n# crontab-lint: disable=E304\n61 * * * * x", rules=()) == []

    def test_command_line(self) -> None:
        assert issues(JOBS, rules=("-W201",)) == [(2, 13, "W501")]
        assert issues(JOBS, rules=("-W",)) == []

    def test_command_line_last_wins(self) -> None:
        assert issues(JOBS, rules=("-W", "+W201")) == [(1, 1, "W201")]
        assert issues(JOBS, rules=("+W201", "-W")) == []
        assert issues(JOBS, rules=("-W201", "+W201")) == [(1, 1, "W201"), (2, 13, "W501")]

    def test_command_line_disable_wins(self) -> None:
        text = f"{JOBS}# crontab-lint: enable=W501\n{JOBS}"
        assert issues(text, rules=("-W5",)) == [(1, 1, "W201")]

    def test_command_line_enable_wins(self) -> None:
        text = f"# crontab-lint: disable=W501\n{JOBS}"
        # The overridden directive is not reported as unused.
        assert issues(text, rules=("+W501",)) == [(2, 1, "W201"), (3, 13, "W501")]
        assert issues(text, rules=("+W",)) == [(2, 1, "W201"), (3, 13, "W501")]

    def test_command_line_enable_other_code(self) -> None:
        text = f"# crontab-lint: disable=W501\n{JOBS}"
        assert issues(text, rules=("+W201",)) == [(2, 1, "W201")]

    def test_command_line_enable_next_line(self) -> None:
        text = "MAILTO=root\n# crontab-lint: disable-next-line=W501\n0 0 * * * %"
        assert issues(text, rules=("+W501",)) == [(3, 11, "W501")]

    def test_empty_file(self) -> None:
        # E401 is reported on line 1, which an empty file doesn't have.
        diagnostics = lint(
            "", overrides=Settings(dialect=POSIX, system=True, rules=operations("-E401"))
        )
        assert diagnostics == []

    def test_crlf(self) -> None:
        text = f"# crontab-lint: disable=W201,W501\r\n{JOBS}"
        # The carriage return is harmless in a comment, and the directive reads
        # without it.
        assert issues(text, rules=()) == [(1, 34, "W105")]

    def test_directive_errors_can_be_disabled(self) -> None:
        text = "# crontab-lint: disable=E902\n# crontab-lint: disable=X1"
        assert issues(text, rules=()) == []


class TestUnusedDisable:
    def test_unused(self) -> None:
        text = f"MAILTO=root\n# crontab-lint: disable=W501,E304\n{JOBS}"
        assert issues(text, rules=()) == [(2, 30, "W901")]
        assert [d.message for d in lint(text, overrides=Settings(dialect=VIXIE))] == [
            "unused disable: 'E304' suppresses nothing"
        ]

    def test_unused_prefix(self) -> None:
        assert issues(f"# crontab-lint: disable=W2,E\n{JOBS}", rules=()) == [
            (1, 28, "W901"),
            (3, 13, "W501"),
        ]

    def test_next_line(self) -> None:
        text = f"MAILTO=root\n# crontab-lint: disable-next-line=W501\n{JOBS}"
        assert issues(text, rules=()) == [(2, 35, "W901"), (4, 13, "W501")]

    def test_shadowed(self) -> None:
        # The second one decides for W201, so the first one is useless.
        text = f"# crontab-lint: disable=W201\n# crontab-lint: disable=W201\n{JOBS}"
        assert issues(text, rules=()) == [(1, 25, "W901"), (4, 13, "W501")]

    def test_enable_is_not_reported(self) -> None:
        assert issues(f"MAILTO=root\n# crontab-lint: enable=E304\n{JOBS}", rules=()) == [
            (4, 13, "W501")
        ]

    def test_command_line_is_not_reported(self) -> None:
        text = f"MAILTO=root\n{JOBS}"
        assert issues(text, rules=("-E304", "-W501")) == []

    def test_disable_w901(self) -> None:
        text = f"# crontab-lint: disable=W901\n# crontab-lint: disable=E3\n{JOBS}"
        assert issues(text, rules=()) == [(3, 1, "W201"), (4, 13, "W501")]

    def test_unused_w901_disable(self) -> None:
        text = f"MAILTO=root\n# crontab-lint: disable=W901\n{JOBS}"
        assert issues(text, rules=()) == [(2, 25, "W901"), (4, 13, "W501")]

    def test_disable_w901_from_command_line(self) -> None:
        text = f"MAILTO=root\n# crontab-lint: disable=E3\n{JOBS}"
        assert issues(text, rules=("-W901",)) == [(4, 13, "W501")]


class TestDialect:
    def test_sets_dialect(self) -> None:
        text = "MAILTO=root\n0~30 * * * * x\n"
        assert lint(text, overrides=Settings(dialect=CRONIE)) == []
        assert lint(f"# crontab-lint: dialect=cronie\n{text}") == []

    def test_caller_wins(self) -> None:
        text = "# crontab-lint: dialect=cronie\nMAILTO=root\n0~30 * * * * x\n"
        assert [d.code for d in lint(text, overrides=Settings(dialect=VIXIE))] == ["W307"]
        assert [d.code for d in lint(text, overrides=Settings(dialect=POSIX))] == ["E201", "E306"]

    def test_applies_to_lines_before(self) -> None:
        text = "MAILTO=root\n0~30 * * * * x\n# crontab-lint: dialect=cronie\n"
        assert lint(text) == []

    def test_with_disable(self) -> None:
        text = f"# crontab-lint: dialect=vixie disable=W201\n{JOBS}"
        assert [d.code for d in lint(text)] == ["W501"]


class TestErrors:
    @pytest.mark.parametrize(
        ("line", "column", "code", "message"),
        [
            ("# crontab-lint:", 16, "E901", "empty directive"),
            ("# crontab-lint:   ", 16, "E901", "empty directive"),
            (
                "# crontab-lint: disabled=W201",
                17,
                "E901",
                "unknown directive 'disabled' (expected one of: dialect, disable, "
                "enable, disable-next-line)",
            ),
            ("# crontab-lint: disable", 17, "E901", "missing value for 'disable'"),
            ("# crontab-lint: disable=", 17, "E901", "missing value for 'disable'"),
            ("# crontab-lint: dialect=", 17, "E901", "missing value for 'dialect'"),
            (
                "# crontab-lint: disable=W999",
                25,
                "E902",
                "unknown rule code or prefix 'W999'",
            ),
            (
                "# crontab-lint: enable=W201,w002",
                29,
                "E902",
                "unknown rule code or prefix 'w002'",
            ),
            (
                "# crontab-lint: enable=W201,,W202",
                29,
                "E902",
                "unknown rule code or prefix ''",
            ),
            (
                "# crontab-lint: dialect=systemd",
                25,
                "E903",
                "unknown dialect 'systemd' (expected one of: posix, vixie, cronie, busybox)",
            ),
        ],
    )
    def test_error(self, line: str, column: int, code: str, message: str) -> None:
        assert [(d.line, d.column, d.code, d.message) for d in lint(f"{line}\n")] == [
            (1, column, code, message)
        ]

    def test_conflicting_dialects(self) -> None:
        text = "# crontab-lint: dialect=vixie\n\n# crontab-lint: dialect=cronie\n"
        assert [(d.line, d.column, d.code, d.message) for d in lint(text)] == [
            (3, 25, "E905", "dialect 'cronie' conflicts with 'vixie' set on line 1")
        ]
        # The first one wins.
        assert parse_directives(text.splitlines()).dialect == "vixie"

    def test_repeated_dialect(self) -> None:
        text = "# crontab-lint: dialect=vixie\n# crontab-lint: dialect=vixie\n"
        assert [(d.line, d.column, d.code, d.message) for d in lint(text)] == [
            (2, 25, "E905", "dialect 'vixie' already set on line 1")
        ]

    def test_valid_items_still_apply(self) -> None:
        text = f"# crontab-lint: disable=W201,nope,W501\n{JOBS}"
        assert issues(text, rules=()) == [(1, 30, "E902")]

    def test_unknown_dialect_keeps_default(self) -> None:
        assert parse_directives(["# crontab-lint: dialect=x"]).dialect is None


@pytest.mark.usefixtures("retired_rules")
class TestRetiredRules:
    def lint(self, text: str) -> list[tuple[int, int, str, str]]:
        diagnostics = lint(text, overrides=Settings(dialect=CRONIE))
        return [(d.line, d.column, d.code, d.message) for d in diagnostics]

    def test_deprecated_is_still_reported(self) -> None:
        assert self.lint("MAILTO=root\nRANDOM_DELAY=x\n") == [
            (
                2,
                14,
                "W208",
                "RANDOM_DELAY must be a number of minutes from 0 to 1440, not 'x' "
                "(to be replaced by W299: deprecated since 1.3, obsolete in 2.0)",
            )
        ]

    def test_deprecated_with_replacement(self) -> None:
        # The selector also covers W299, which is not reported as unused.
        text = "MAILTO=root\n# crontab-lint: disable=W208\nRANDOM_DELAY=x\n"
        assert self.lint(text) == [
            (2, 25, "W902", "W208 will be replaced by W299: deprecated since 1.3, obsolete in 2.0")
        ]

    def test_deprecated_without_replacement(self) -> None:
        text = "# crontab-lint: disable=W207\nMAILTO=-root\n"
        assert self.lint(text) == [(1, 25, "W902", "W207 will be removed: deprecated since 1.3")]

    def test_obsolete_with_replacement(self) -> None:
        text = "MAILTO=root\n# crontab-lint: disable=E298\n"
        assert self.lint(text) == [
            (2, 25, "E904", "use W203 instead of E298: deprecated since 1.3, obsolete since 2.0")
        ]

    def test_obsolete_without_replacement(self) -> None:
        text = "MAILTO=root\n# crontab-lint: disable=E299\n"
        assert self.lint(text) == [
            (2, 25, "E904", "E299 is no longer reported: obsolete since 2.0")
        ]

    def test_prefix_is_kept(self) -> None:
        text = "MAILTO=root\n# crontab-lint: disable=E2\n"
        assert [code for _, _, code, _ in self.lint(text)] == ["W901"]

    def test_w902_can_be_disabled(self) -> None:
        text = (
            "# crontab-lint: disable-next-line=W902\n# crontab-lint: disable=W207\nMAILTO=-root\n"
        )
        assert self.lint(text) == []

    def test_w902_not_disabled_on_its_own_line(self) -> None:
        text = "# crontab-lint: disable=W902,W207\nMAILTO=-root\n"
        assert self.lint(text) == [
            (1, 25, "W901", "unused disable: 'W902' suppresses nothing"),
            (1, 30, "W902", "W207 will be removed: deprecated since 1.3"),
        ]
