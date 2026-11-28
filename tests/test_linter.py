import pytest

from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.dialects import VIXIE
from crontab_lint.linter import Settings, lint
from crontab_lint.rules import RULES
from helpers import issues, messages

# Prepended to the jobs of the tests that keep W201, so that they don't get it.
MAILTO = "MAILTO=admin@example.com\n"


class TestCleanFiles:
    @pytest.mark.parametrize(
        "text",
        [
            "",
            "\n",
            "   \n\t",
            "# only a comment",
            "   # indented comment",
            "#* * * * * commented out, not a job",
            "SHELL=/bin/bash\nPATH=/usr/bin:/bin",
            f"{MAILTO}* * * * * echo hello",
            f"{MAILTO}*/5 9-17 * * mon-fri /usr/local/bin/check --quiet",
            f"{MAILTO}0 0 1 jan,jul * /usr/bin/backup",
            f"{MAILTO}  0 3 * * *   indented.sh  ",
            f"{MAILTO}0\t3\t*\t*\t*\ttabs.sh",
            f"{MAILTO}0 0 29 2 * leap-day.sh",
            f"{MAILTO}0 0 31 1-3 * runs-in-january-and-march.sh",
            f"{MAILTO}@reboot /usr/bin/start",
            f"{MAILTO}@hourly x\n@daily x\n@midnight x\n@weekly x",
            f"{MAILTO}@monthly x\n@yearly x\n@annually x",
            f"{MAILTO}0 0 * * * date +\\%Y-\\%m-\\%d",
            f"{MAILTO}0 0 * * * echo '# not a comment'",
            "MAILTO = admin\n* * * * * spaces-around-equals",
            "  MAILTO=admin\n* * * * * indented-assignment",
            "\nMAILTO='a@b'\n\n# comment\n* * * * * x",
        ],
    )
    def test_user(self, text: str) -> None:
        assert issues(text, rules=()) == []

    @pytest.mark.parametrize(
        "text",
        [
            f"{MAILTO}17 * * * * root cd / && run-parts /etc/cron.hourly",
            f"{MAILTO}@reboot www-data /usr/bin/warm-cache",
            f"{MAILTO}0 0 * * * _apt x",
            f"{MAILTO}0 0 * * * svc.account-1 x",
            f"{MAILTO}0 0 * * * MACHINE$ x",
        ],
    )
    def test_system(self, text: str) -> None:
        assert issues(text, system=True, rules=()) == []


class TestDiagnostic:
    def test_fields(self) -> None:
        assert lint(f"{MAILTO}61 * * * * x\n", overrides=Settings(dialect=VIXIE)) == [
            Diagnostic(RULES["E304"], 2, 1, "minute value 61 out of range 0-59")
        ]

    def test_sorted_by_position(self) -> None:
        assert issues("x y\n* * * 13 * a %\n61 * * * * b", rules=()) == [
            (1, 1, "E101"),
            (2, 1, "W201"),
            (2, 7, "E304"),
            (2, 14, "W501"),
            (3, 1, "E304"),
        ]


class TestStructure:
    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("*", [(1, 2, "E301")]),
            ("* * * *", [(1, 8, "E301")]),
            ("* * * * *", [(1, 10, "W503")]),
            ("* * * * *   ", [(1, 13, "W503")]),
            ("@daily", [(1, 7, "W503")]),
            ("@daily   ", [(1, 10, "W503")]),
        ],
    )
    def test_missing_fields_or_command(
        self, job: str, expected: list[tuple[int, int, str]]
    ) -> None:
        assert issues(job) == expected

    @pytest.mark.parametrize(
        ("job", "message"),
        [
            ("* * *", "expected 5 time fields, found 3"),
            ("* * * * *", "missing command: vixie runs an empty command"),
        ],
    )
    def test_messages(self, job: str, message: str) -> None:
        assert messages(job) == [message]

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("* * * * * root", [(1, 15, "W503")]),
            ("* * * * *", [(1, 10, "E402")]),
            ("@daily", [(1, 7, "E402")]),
            ("@daily root", [(1, 12, "W503")]),
        ],
    )
    def test_system_missing_user_or_command(
        self, job: str, expected: list[tuple[int, int, str]]
    ) -> None:
        assert issues(job, system=True) == expected

    def test_system_message_without_user(self) -> None:
        assert messages("* * * * *", system=True) == ["missing user field (system crontab)"]

    @pytest.mark.parametrize(
        ("line", "column"),
        [
            ("export FOO=bar", 1),
            ("FOO BAR=1", 1),
            ("  run-me.sh", 3),
            ("=value", 1),
        ],
    )
    def test_unrecognized_line(self, line: str, column: int) -> None:
        assert issues(line) == [(1, column, "E101")]

    def test_unrecognized_line_message(self) -> None:
        assert messages("export FOO=bar") == [
            "expected a job or an environment assignment (NAME=value)"
        ]


class TestE302SpecialSchedule:
    @pytest.mark.parametrize("special", ["@foo", "@", "@Daily", "@every5m", "@@daily"])
    def test_unknown(self, special: str) -> None:
        assert issues(f"{special} x") == [(1, 1, "E302")]

    def test_message(self) -> None:
        assert messages("@foo x") == ["unknown special schedule '@foo'"]

    def test_unknown_in_system_crontab_still_checks_user(self) -> None:
        assert issues("@foo /bin/x y", system=True) == [(1, 1, "E302"), (1, 6, "E403")]


class TestFieldErrors:
    """E303-E307 are detected by `crontab_lint.fields`; check their positions."""

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("* x * * * a", [(1, 3, "E303")]),
            ("* 1,,2 * * * a", [(1, 5, "E303")]),
            ("* * 32 * * a", [(1, 5, "E304")]),
            ("* * * 0 * a", [(1, 7, "E304")]),
            ("* * * * 8 a", [(1, 9, "E304")]),
            ("* 10-2 * * * a", [(1, 3, "W306")]),
            ("*/0 * * * * a", [(1, 3, "E307")]),
            ("  1-3/0\t* * * * a", [(1, 7, "E307")]),
            (
                "61 25 32 13 8 a",
                [(1, 1, "E304"), (1, 4, "E304"), (1, 7, "E304"), (1, 10, "E304"), (1, 13, "E304")],
            ),
        ],
    )
    def test_position(self, job: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(job) == expected

    def test_invalid_fields_skip_schedule_warnings(self) -> None:
        # Would be W301 if the hour were valid.
        assert issues("0 x 31 2 mon a") == [(1, 3, "E303")]
        # Would be W302 if the minute were valid.
        assert issues("60 0 31 2 * a") == [(1, 1, "E304")]


class TestE102MissingNewline:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("* * * * * x", [(1, 12, "E102")]),
            ("# comment", [(1, 10, "E102")]),
            ("\n\nFOO=bar", [(3, 8, "E102")]),
        ],
    )
    def test_missing(self, text: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(text, add_newline=False) == expected

    def test_last_line_is_still_checked(self) -> None:
        assert issues("61 * * * * x", add_newline=False) == [(1, 1, "E304"), (1, 13, "E102")]


class TestCarriageReturn:
    def test_crlf(self) -> None:
        # Cron strips it from assignments, but keeps it in commands.
        assert issues("MAILTO=a\r\n* * * * * x\r\n") == [(1, 9, "W105"), (2, 12, "W104")]

    def test_crlf_blank_and_comment(self) -> None:
        # Cron rejects a line holding only a carriage return.
        assert issues("\r\n# c\r\n") == [(1, 1, "E103"), (1, 1, "W105")]
        assert issues("  \r\n") == [(1, 3, "E103"), (1, 3, "W105")]

    def test_harmless_lines(self) -> None:
        # Only W105 tells about a carriage return in a comment or an assignment.
        assert issues("# c\r\nFOO=bar\r\n") == [(1, 4, "W105")]

    def test_first_only(self) -> None:
        assert issues("# a\n# b\r\n# c\r\n") == [(2, 4, "W105")]

    def test_line_still_checked(self) -> None:
        assert issues("61 * * * * x\r\n") == [(1, 1, "E304"), (1, 13, "W104"), (1, 13, "W105")]

    def test_no_command(self) -> None:
        assert issues("* * * * *\r\n") == [(1, 10, "W105"), (1, 10, "W503")]

    def test_messages(self) -> None:
        assert messages("* * * * * x\r\n\r\n") == [
            "carriage return at the end of the line (DOS line ending): cron keeps "
            "it at the end of the command",
            "carriage return at the end of the line (DOS line ending): use Unix line endings",
            "line holding only a carriage return (DOS line ending): cron rejects the crontab",
        ]

    def test_carriage_return_in_the_middle_is_part_of_the_command(self) -> None:
        assert issues("* * * * * x\ry") == []


class TestE403User:
    @pytest.mark.parametrize(
        ("job", "column"),
        [
            ("0 0 * * * /usr/bin/backup --all", 11),
            ("0 0 * * * 1root x", 11),
            ("0 0 * * * -root x", 11),
            ("0 0 * * * ro:ot x", 11),
            ("0 0 * * * root$$ x", 11),
            ("@reboot ./start.sh now", 9),
        ],
    )
    def test_invalid_user(self, job: str, column: int) -> None:
        assert issues(job, system=True) == [(1, column, "E403")]

    def test_message(self) -> None:
        assert messages("0 0 * * * /bin/x y", system=True) == ["invalid user name '/bin/x'"]

    def test_user_crontab_does_not_check_user(self) -> None:
        assert issues("0 0 * * * /usr/bin/backup --all") == []


class TestW201MailtoMissing:
    @pytest.mark.parametrize(
        ("text", "line"),
        [
            ("* * * * * x", 1),
            ("# header\nSHELL=/bin/sh\n\n@daily x\n* * * * * y", 4),
            ("MAILTOX=a\nMAIL_TO=a\nmailto=a\n* * * * * x", 4),
            ("x=1\n0 0 * * *", 2),
        ],
    )
    def test_missing(self, text: str, line: int) -> None:
        assert (line, 1, "W201") in issues(text, rules=())

    def test_message(self) -> None:
        assert messages("* * * * * x", rules=()) == [
            "MAILTO is not set: job output is mailed to the crontab owner"
        ]

    @pytest.mark.parametrize("text", ["", "# no jobs", "SHELL=/bin/sh", "export X=1"])
    def test_not_reported_without_jobs(self, text: str) -> None:
        assert "W201" not in [code for _, _, code in issues(text, rules=())]

    def test_system_crontab(self) -> None:
        assert issues("* * * * * root x", system=True, rules=()) == [(1, 1, "W201")]


class TestW202MailtoAfterFirstJob:
    def test_after(self) -> None:
        assert issues("* * * * * x\nMAILTO=a\n* * * * * y") == [(2, 1, "W202")]

    def test_message(self) -> None:
        assert messages("\n* * * * * x\nMAILTO=a") == [
            "MAILTO is only set after the first job (line 2): jobs above this line do not use it"
        ]

    def test_first_assignment_counts(self) -> None:
        assert issues("MAILTO=a\n* * * * * x\nMAILTO=b") == []


class TestW501Percent:
    @pytest.mark.parametrize(
        ("job", "column"),
        [
            ("0 0 * * * date +%F", 17),
            ("0 0 * * * date +\\%Y-%m", 21),
            ("@daily printf '100%'", 19),
            ("0 0 * * * mail -s hi root%body%", 26),
        ],
    )
    def test_unescaped(self, job: str, column: int) -> None:
        assert issues(job) == [(1, column, "W501")]

    @pytest.mark.parametrize(
        "job",
        [
            "0 0 * * * date +\\%F",
            "0 0 * * * echo no-percent",
        ],
    )
    def test_ok(self, job: str) -> None:
        assert issues(job) == []

    def test_percent_in_user_field_is_not_the_command(self) -> None:
        assert issues("0 0 * * * us%er x", system=True) == [(1, 11, "E403")]


class TestW301DayOrSemantics:
    @pytest.mark.parametrize(
        "job",
        ["0 0 1 * mon x", "0 0 1-7 * 1 x", "0 0 13 * fri x", "0 0 1,15 * 0-6 x"],
    )
    def test_both_restricted(self, job: str) -> None:
        assert issues(job) == [(1, 5, "W301")]

    @pytest.mark.parametrize(
        "job",
        [
            "0 0 1 * * x",
            "0 0 * * mon x",
            "0 0 */2 * mon x",
            "0 0 1 * */2 x",
            "0 0 * * * x",
        ],
    )
    def test_ok(self, job: str) -> None:
        assert issues(job) == []

    def test_does_not_check_date(self) -> None:
        # The job runs on Mondays in February, so no W302.
        assert issues("0 0 30 feb mon x") == [(1, 5, "W301")]


class TestW302ImpossibleDate:
    @pytest.mark.parametrize(
        "job",
        [
            "0 0 30 2 * x",
            "0 0 31 feb * x",
            "0 0 31 4 * x",
            "0 0 31 apr,jun,sep,nov * x",
            "0 0 30-31 2 * x",
        ],
    )
    def test_never_runs(self, job: str) -> None:
        assert issues(job) == [(1, 5, "W302")]

    def test_message(self) -> None:
        assert messages("0 0 31 4,6 * x") == [
            "the job never runs: day 31 does not exist in month 4,6"
        ]

    @pytest.mark.parametrize(
        "job",
        [
            "0 0 29 2 * x",
            "0 0 30 1 * x",
            "0 0 31 4,5 * x",
            "0 0 29-31 2 * x",
            "0 0 31 * * x",
        ],
    )
    def test_ok(self, job: str) -> None:
        assert issues(job) == []


class TestW203EmptyMailto:
    @pytest.mark.parametrize(
        ("text", "column"),
        [
            ("MAILTO=", 8),
            ('MAILTO=""', 9),
            ("MAILTO=''", 9),
            ("MAILTO =   ", 12),
        ],
    )
    def test_empty(self, text: str, column: int) -> None:
        assert issues(text) == [(1, column, "W203")]

    def test_message(self) -> None:
        assert messages("MAILTO=") == ["MAILTO is empty: no mail is sent, job errors go unnoticed"]

    @pytest.mark.parametrize("value", ["root", "a@example.com", "'root'", "0"])
    def test_not_empty(self, value: str) -> None:
        assert issues(f"MAILTO={value}") == []

    def test_counts_as_set(self) -> None:
        # W203, but no W201.
        assert issues("MAILTO=\n* * * * * x", rules=()) == [(1, 8, "W203")]


class TestE502CommandStartsWithStar:
    @pytest.mark.parametrize(
        ("job", "column"),
        [("0 0 * * * * x", 11), ("0 0 * * * */5 x", 11), ("@daily * x", 8)],
    )
    def test_star(self, job: str, column: int) -> None:
        assert issues(job) == [(1, column, "E502")]

    def test_message(self) -> None:
        assert messages("0 0 * * * * x") == ["command starts with '*': likely an extra time field"]

    @pytest.mark.parametrize("job", ["0 0 * * * x *", "0 0 * * * ls ./*"])
    def test_ok(self, job: str) -> None:
        assert issues(job) == []

    def test_system_crontab_checks_after_user(self) -> None:
        assert issues("0 0 * * * root * x", system=True) == [(1, 16, "E502")]
        assert issues("0 0 * * * * root x", system=True) == [(1, 11, "E403")]


class TestStyleSeverity:
    def test_severity_and_position(self) -> None:
        diagnostics = lint(f"{MAILTO}0 1-5/1 * * * x\n", overrides=Settings(dialect=VIXIE))
        assert [(d.line, d.column, d.code, d.severity) for d in diagnostics] == [
            (2, 7, "S301", Severity.STYLE)
        ]

    def test_style_does_not_invalidate_the_schedule(self) -> None:
        # The date checks still run after a style problem.
        assert issues("0 0 30 1-1 * x") == [(1, 8, "S304")]
        assert issues("0 0 30,30 2 * x") == [(1, 5, "W302"), (1, 8, "S305")]
