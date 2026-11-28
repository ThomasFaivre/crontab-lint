import re
from pathlib import Path

import pytest

from crontab_lint.dialects import (
    BUSYBOX,
    CRONIE,
    DEFAULT_DIALECT,
    DIALECTS,
    POSIX,
    SPECIAL_SCHEDULES,
    VIXIE,
    Dialect,
)
from crontab_lint.linter import Settings, lint
from helpers import issues, messages


def test_default_is_posix() -> None:
    assert DEFAULT_DIALECT is POSIX
    assert lint("*/5 * * * * x\n") == lint("*/5 * * * * x\n", overrides=Settings(dialect=POSIX))
    assert lint("*/5 * * * * x\n") != []


class TestBusybox:
    @pytest.mark.parametrize(
        "text",
        [
            "MAILTO=root\n*/5 9-17 * jan-jun mon-fri x\n",
            "MAILTO=root\nSHELL=/bin/sh\n",
            "MAILTO=root\n0 0 * * 6 date +%F\n",
            "MAILTO=root\n0 0 1-31/2 * * odd-days\n",
            "MAILTO=root\n0 0 * * * x",
        ],
    )
    def test_clean(self, text: str) -> None:
        assert lint(text, overrides=Settings(dialect=BUSYBOX)) == []

    def test_sunday_is_not_7(self) -> None:
        assert issues("0 0 * * 7 x", BUSYBOX) == [(1, 9, "E304")]

    def test_reversed_range_wraps(self) -> None:
        assert issues("0 22-2 * * * x", BUSYBOX) == [(1, 3, "W303")]
        assert messages("0 22-2 * * * x", BUSYBOX) == ["hour range '22-2' wraps around: 22-23,0-2"]
        assert issues("0 0 * * fri-mon x", BUSYBOX) == [(1, 9, "W303")]

    def test_wrapped_range_values(self) -> None:
        # 30-2 in months wraps to 30-31 of Dec, Jan and Feb: it runs.
        assert issues("0 0 30 12-2 * x", BUSYBOX) == [(1, 8, "W303")]

    @pytest.mark.parametrize(
        ("field", "message"),
        [
            ("*/2", "'*/2' matches days 2, 4, 6, ..."),
            ("*/10", "'*/10' matches days 10, 20, 30"),
            ("*/15", "'*/15' matches days 15, 30"),
            ("*/20", "'*/20' matches day 20"),
            ("*/31", "'*/31' matches day 31"),
        ],
    )
    def test_day_of_month_step(self, field: str, message: str) -> None:
        assert issues(f"0 0 {field} * * x", BUSYBOX) == [(1, 5, "W304")]
        assert messages(f"0 0 {field} * * x", BUSYBOX) == [
            f"busybox counts day-of-month steps from day 0: {message}"
        ]

    @pytest.mark.parametrize("field", ["*/32", "*/100"])
    def test_day_of_month_step_matches_no_day(self, field: str) -> None:
        # No W302 on top: that check skips day-of-month fields starting with '*'.
        assert issues(f"0 0 {field} 2 * x", BUSYBOX) == [(1, 7, "W305")]
        assert messages(f"0 0 {field} * * x", BUSYBOX) == [
            f"step {field[2:]} is too large: busybox counts day-of-month steps from "
            f"day 0, so {field!r} matches no day"
        ]

    def test_day_of_month_useless_step(self) -> None:
        assert issues("0 0 */1 * * x", BUSYBOX) == [(1, 7, "S301")]

    def test_day_of_month_step_on_range(self) -> None:
        # Only '*' counts from day 0.
        assert issues("0 0 1-31/2 * * x", BUSYBOX) == []
        assert issues("0 0 1-31/31 * * x", BUSYBOX) == [(1, 10, "W305")]

    @pytest.mark.parametrize(
        ("job", "expected", "message"),
        [
            (
                "0 22-2/5 * * * x",
                [(1, 3, "W303"), (1, 8, "W305")],
                "step 5 is too large for '22-2' (5 values): '22-2/5' only matches 22",
            ),
            ("0 22-2/4 * * * x", [(1, 3, "W303")], None),
            ("0 22-2/1 * * * x", [(1, 3, "W303"), (1, 8, "S301")], None),
        ],
    )
    def test_step_on_wrapped_range(
        self, job: str, expected: list[tuple[int, int, str]], message: str | None
    ) -> None:
        assert issues(job, BUSYBOX) == expected
        if message is not None:
            assert messages(job, BUSYBOX)[1] == message

    def test_no_percent_translation(self) -> None:
        assert issues("0 0 * * * printf '100%'", BUSYBOX) == []

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("0 0 * * * echo a#b", [(1, 17, "W502")]),
            ('0 0 * * * echo "issue #42"', [(1, 23, "W502")]),
            ("0 0 * * * echo 'a #b'", [(1, 19, "W502")]),
            ("0 0 * * * echo ${#x}", [(1, 18, "W502")]),
            ("0 0 * * * curl https://x/#y", [(1, 26, "W502")]),
            ("0 0 * * *# x", [(1, 10, "W502"), (1, 10, "W503")]),
            ("0 0 * * * # x", [(1, 11, "W502"), (1, 11, "W503")]),
            ("0 0 * *#* x", [(1, 8, "E301"), (1, 8, "W502")]),
            ("0 0 * * #* x", [(1, 8, "E301"), (1, 9, "W502")]),
        ],
    )
    def test_hash_cuts_the_line(self, job: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(job, BUSYBOX) == expected

    def test_hash_cuts_an_unrecognized_line(self) -> None:
        assert issues("  foo # bar", BUSYBOX) == [(1, 3, "E101")]

    @pytest.mark.parametrize(
        "job",
        [
            "0 0 * * * x # comment",
            "0 0 * * * x\t# comment",
            "0 0 * * * echo 'a' # comment",
            '0 0 * * * echo "a b" #comment #2',
            "@daily x # comment",
        ],
    )
    def test_hash_as_shell_comment(self, job: str) -> None:
        # The shell would ignore the rest of the line too.
        assert [code for _, _, code in issues(job, BUSYBOX)] in ([], ["N301"])

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("MAILTO=#x", [(1, 8, "W203"), (1, 8, "W502")]),
            ("MAILTO=a#b", [(1, 9, "W502")]),
            ("MAILTO=root #comment", []),
            ("SHELL='/bin/sh #x'", [(1, 7, "W205"), (1, 16, "W502")]),
        ],
    )
    def test_hash_cuts_assignments(self, text: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(text, BUSYBOX) == expected

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            # A day field restricts the days unless every entry of its array
            # is set. Day-of-month has an entry 0, set by '*' or a wrapping
            # range only, so 1-31 restricts the days.
            ("0 0 * * 1 x", []),
            ("0 0 15 * 0-6 x", []),
            ("0 0 15 * sun-sat x", []),
            ("0 0 1-31 * 1 x", [(1, 5, "W301")]),
            ("0 0 */2 * 1 x", [(1, 5, "W301"), (1, 5, "W304")]),
            ("0 0 */2,1-31 * 1 x", [(1, 5, "W304")]),
            ("0 0 25-24 * 1 x", [(1, 5, "W303")]),
            ("0 0 20-10 * 1 x", [(1, 5, "W301"), (1, 5, "W303")]),
            ("0 0 31 2 0-6 x", [(1, 5, "W302")]),
        ],
    )
    def test_restricted_day_fields(self, job: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(job, BUSYBOX) == expected

    def test_redundant_wrapping_range(self) -> None:
        # Removing 20-10 would unset entry 0, restricting the days.
        assert issues("0 0 20-10,1-31 * * x", BUSYBOX) == [(1, 5, "W303")]

    def test_hash_message(self) -> None:
        assert messages("0 0 * * * a#b", BUSYBOX) == [
            "busybox cuts the line at the first '#', even inside a word or quotes: "
            "the rest is ignored"
        ]

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("0 0 * * * a \\\nb", []),
            ("0 0 * * * a \\\nb \\\n  c", []),
            ("MAILTO=ro\\\not\n0 0 * * * x", []),
            ("0 0 * * * a \\", []),
            ("# last line \\", []),
            # Errors are reported where they are in the file.
            ("0 0 * * \\\n61 x", [(2, 1, "E304")]),
            ("0 0 * * \\\n  7 x", [(2, 3, "E304")]),
            # No space is added: "* *" + "* x" is "* ** x", with 5 fields.
            (
                "0 0 * *\\\n* x",
                [(1, 7, "E303"), (2, 3, "E303"), (2, 4, "W503")],
            ),
            # The CR ends the line: the backslash doesn't join the next one.
            (
                "0 0 * * * a \\\r\nb",
                [(1, 14, "W104"), (1, 14, "W105"), (2, 1, "E101")],
            ),
        ],
    )
    def test_line_continuation(self, text: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(text, BUSYBOX) == expected

    def test_joined_lines_are_one_entry(self) -> None:
        entries = ["MAILTO=root"] + [f"0 0 * * * job{i} \\\n  arg" for i in range(254)]
        assert lint("\n".join(entries) + "\n", overrides=Settings(dialect=BUSYBOX)) == []

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("# old job \\\n0 1 * * * lost", [(1, 11, "W103")]),
            ("# a \\\n\\\n  \\\n0 0 * * * x", [(3, 3, "W103")]),
            ("# a \\\n\n0 0 * * * x", []),
        ],
    )
    def test_joined_comment(self, text: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(text, BUSYBOX) == expected

    def test_joined_comment_message(self) -> None:
        assert messages("# old job \\\n0 1 * * * lost", BUSYBOX) == [
            "busybox joins the next line to a comment ending with a backslash: line 2 is ignored"
        ]

    @pytest.mark.parametrize("name", ["HOME", "FOO", "CRON_TZ", "mailto"])
    def test_ignored_variables(self, name: str) -> None:
        assert issues(f"{name}=x", BUSYBOX) == [(1, 1, "W204")]
        assert messages(f"{name}=x", BUSYBOX) == [
            f"{name} is ignored by busybox, which only reads MAILTO, PATH, SHELL"
        ]

    def test_ignored_mailto_does_not_count(self) -> None:
        assert issues("mailto=root\n0 0 * * * x", BUSYBOX, rules=()) == [
            (1, 1, "W204"),
            (2, 1, "W201"),
        ]

    @pytest.mark.parametrize(
        ("text", "column", "message"),
        [
            (
                "SHELL = /bin/sh",
                1,
                "busybox does not allow spaces around '=': the assignment is ignored",
            ),
            (
                "SHELL =/bin/sh",
                1,
                "busybox does not allow spaces around '=': the assignment is ignored",
            ),
            (
                "SHELL= /bin/sh",
                1,
                "busybox does not allow spaces around '=': the assignment is ignored",
            ),
            (
                "SHELL=/bin/sh -e",
                7,
                "busybox only uses the first word of the value: SHELL is set to '/bin/sh'",
            ),
        ],
    )
    def test_malformed_assignment(self, text: str, column: int, message: str) -> None:
        assert issues(text, BUSYBOX) == [(1, column, "W206")]
        assert messages(text, BUSYBOX) == [message]

    def test_mailto_with_spaces_is_ignored(self) -> None:
        assert issues("MAILTO = root\n0 0 * * * x", BUSYBOX, rules=()) == [
            (1, 1, "W206"),
            (2, 1, "W201"),
        ]

    @pytest.mark.parametrize(
        ("text", "value"),
        [('MAILTO="root"\n', '"root"'), ("SHELL='/bin/sh'\n", "'/bin/sh'")],
    )
    def test_quotes_are_kept(self, text: str, value: str) -> None:
        assert issues(text, BUSYBOX) == [(1, text.index("=") + 2, "W205")]
        name = text.split("=", maxsplit=1)[0]
        assert messages(text, BUSYBOX) == [f"busybox keeps the quotes: {name} is set to {value!r}"]

    def test_empty_mailto(self) -> None:
        assert issues("MAILTO=", BUSYBOX) == [(1, 8, "W203")]
        assert issues('MAILTO=""', BUSYBOX) == [(1, 8, "W205")]

    def test_missing_mailto_message(self) -> None:
        assert messages("0 0 * * * x", BUSYBOX, rules=()) == [
            "MAILTO is not set: busybox does not mail job output"
        ]

    def test_no_final_newline_needed(self) -> None:
        assert lint("MAILTO=root\n0 0 * * * x", overrides=Settings(dialect=BUSYBOX)) == []

    def test_no_system_crontab(self) -> None:
        assert issues("MAILTO=root", BUSYBOX, system=True) == [(1, 1, "E401")]

    def test_max_entries(self) -> None:
        entries = ["MAILTO=root", "# comments don't count", ""]
        entries += [f"{i % 60} * * * * job{i}" for i in range(254)]
        assert lint("\n".join(entries) + "\n", overrides=Settings(dialect=BUSYBOX)) == []
        entries += ["0 0 * * * one-too-many", "0 0 * * * and-another"]
        assert issues("\n".join(entries), BUSYBOX) == [(258, 1, "W102")]
        assert messages("\n".join(entries), BUSYBOX) == [
            "busybox reads at most 255 entries (unless the crontab belongs to root): "
            "this entry and all the following ones are ignored"
        ]

    def test_path_depends_on_build(self) -> None:
        assert issues("PATH=/usr/bin:/bin", BUSYBOX) == [(1, 1, "N201")]
        assert messages("PATH=/bin", BUSYBOX) == [
            "busybox ignores PATH when built with FEATURE_CROND_CALL_SENDMAIL (enabled "
            "by default): check your build"
        ]

    @pytest.mark.parametrize("special", sorted(SPECIAL_SCHEDULES))
    def test_specials_depend_on_build(self, special: str) -> None:
        assert issues(f"@{special} x", BUSYBOX) == [(1, 1, "N301")]
        assert messages(f"@{special} x", BUSYBOX) == [
            f"@{special} needs busybox built with FEATURE_CROND_SPECIAL_TIMES (enabled "
            "by default): check your build"
        ]

    def test_unknown_special_is_an_error(self) -> None:
        assert issues("@every5m x", BUSYBOX) == [(1, 1, "E302")]

    @pytest.mark.parametrize("dialect", [VIXIE, CRONIE])
    def test_no_build_notes_elsewhere(self, dialect: Dialect) -> None:
        assert lint("MAILTO=root\nPATH=/bin\n@daily x\n", overrides=Settings(dialect=dialect)) == []


class TestCronie:
    @pytest.mark.parametrize(
        "text",
        [
            "MAILTO=root\n0~30 * * * * x\n",
            "MAILTO=root\n~ ~ * * * x\n",
            "MAILTO=root\n~30 5~ * * * x\n",
            "MAILTO=root\n0 0 * * mon~fri x\n",
            "MAILTO=root\n0 0 * * fri-sun x\n",
            "MAILTO=root\n0 0 * * sat-0 x\n",
            "MAILTO=root\n0 0 * * 5-0/2 x\n",
            "MAILTO=root\n-0 0 * * * x\n",
            "MAILTO=root\n-@daily x\n",
            "MAILTO=root\n0 0 * * * -n x\n",
            "MAILTO=root\nCRON_TZ=Europe/Paris\nRANDOM_DELAY=30\n",
            "RANDOM_DELAY=0\nRANDOM_DELAY=1440\n",
            "MAILTO=$USER@example.com\nMAILFROM=${HOST}\n",
        ],
    )
    def test_clean(self, text: str) -> None:
        assert lint(text, overrides=Settings(dialect=CRONIE)) == []

    @pytest.mark.parametrize(
        ("job", "expected", "message"),
        [
            ("30~0 * * * * x", [(1, 1, "E305")], "minute random range '30~0' is reversed"),
            (
                "0~60 * * * * x",
                [(1, 3, "E304")],
                "minute value 60 out of range 0-59",
            ),
            ("0~x * * * * x", [(1, 3, "E303")], "invalid minute value 'x'"),
            (
                "0~30/5 * * * * x",
                [(1, 5, "E307")],
                "a random range cannot have a step",
            ),
            (
                "5-0 * * * * x",
                [(1, 1, "W306")],
                "minute range '5-0' is reversed: cronie accepts it, but it matches nothing",
            ),
            (
                "0 0 * * sat-mon x",
                [(1, 9, "W306")],
                "day-of-week range 'sat-mon' is reversed: cronie accepts it, but it "
                "matches nothing",
            ),
            ("0 0 * * * -n", [(1, 13, "E501")], "missing command"),
        ],
    )
    def test_errors(self, job: str, expected: list[tuple[int, int, str]], message: str) -> None:
        assert issues(job, CRONIE) == expected
        assert messages(job, CRONIE) == [message]

    @pytest.mark.parametrize("value", ["1441", "-1", "x", "", "1.5"])
    def test_invalid_random_delay(self, value: str) -> None:
        assert issues(f"RANDOM_DELAY={value}", CRONIE) == [(1, 14, "W208")]
        assert messages(f"RANDOM_DELAY={value}", CRONIE) == [
            f"RANDOM_DELAY must be a number of minutes from 0 to 1440, not {value!r}"
        ]

    @pytest.mark.parametrize(
        ("text", "column"),
        [("MAILTO=a=b", 9), ("MAILTO=a/b", 9), ("MAILTO=a b", 9)],
    )
    def test_unsafe_mail_address(self, text: str, column: int) -> None:
        # Unlike vixie, cronie doesn't allow '=' and '/', but its crontab
        # accepts them: crond refuses the address when it sends the mail.
        assert issues(text, CRONIE) == [(1, column, "W207")]

    def test_unsafe_mail_address_messages(self) -> None:
        assert messages("MAILTO=-root\nMAILFROM=-x", CRONIE) == [
            "MAILTO must start with a letter or a digit: cronie refuses it when "
            "sending mail, so it sends no mail, job output is lost",
            "MAILFROM must start with a letter or a digit: cronie refuses it when "
            "sending mail, so it uses the default sender",
        ]

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("0 0 * * fri-sun/2 x", []),
            ("0 0 * * fri-sun/3 x", [(1, 17, "W305")]),
            ("0 0 * * fri-sun/1 x", [(1, 17, "S301")]),
        ],
    )
    def test_step_on_range_to_sunday(self, job: str, expected: list[tuple[int, int, str]]) -> None:
        # fri-sun is 5-7: 3 values.
        assert issues(job, CRONIE) == expected

    def test_random_range_values(self) -> None:
        # A random day in February 30-31 never exists.
        assert issues("0 0 30~31 2 * x", CRONIE) == [(1, 5, "W302")]
        assert issues("0 0 1~28 2 * x", CRONIE) == []
        assert issues("0 0 30 1,3~4 * x", CRONIE) == []

    @pytest.mark.parametrize(
        "job",
        [
            # cronie may pick a day or month that never matches.
            "0 0 29~31 2 * x",
            "0 0 30 1~2 * x",
            "0 0 31 ~ * x",
            "0 0 31,30~31 4 * x",
        ],
    )
    def test_random_range_may_never_run(self, job: str) -> None:
        assert issues(job, CRONIE) == [(1, 5, "W302")]
        assert messages(job, CRONIE)[0].startswith(
            "the job may never run: cronie picks the random values"
        )


class TestNoLineContinuation:
    @pytest.mark.parametrize(
        ("text", "dialect", "expected"),
        [
            (
                "0 0 * * * a \\\nb",
                VIXIE,
                [(1, 13, "W101"), (2, 1, "E101")],
            ),
            ("PATH=/bin\\", CRONIE, [(1, 10, "W101")]),
            ("0 0 * * * a \\", POSIX, [(1, 13, "W101")]),
            ("@daily a\\", VIXIE, [(1, 9, "W101")]),
        ],
    )
    def test_trailing_backslash(
        self, text: str, dialect: Dialect, expected: list[tuple[int, int, str]]
    ) -> None:
        assert issues(text, dialect) == expected

    def test_message(self) -> None:
        assert messages("PATH=/bin\\", VIXIE) == [
            "vixie does not join lines: the backslash is kept and the next line is a separate entry"
        ]

    @pytest.mark.parametrize("dialect", [POSIX, VIXIE, CRONIE])
    def test_comment_is_fine(self, dialect: Dialect) -> None:
        assert lint("# comment \\\n# another\n", overrides=Settings(dialect=dialect)) == []


class TestPosix:
    @pytest.mark.parametrize(
        "text",
        [
            "",
            "# comment\n",
            "0 0 * * * /usr/bin/backup\n",
            "0,30 9-17 1-15 1,6 * x\n",
            "0,30 9-17 * 1,6 1-5 x\n",
            "* * * * 0 sunday\n",
            "  0 0 * * 6\tx\n",
            r"0 0 * * * date +\%F" + "\n",
        ],
    )
    def test_clean(self, text: str) -> None:
        assert lint(text, overrides=Settings(dialect=POSIX)) == []

    @pytest.mark.parametrize(
        ("job", "expected", "message"),
        [
            ("*/5 * * * * x", [(1, 2, "E306")], "steps ('/') are not supported by posix"),
            (
                "0-30/5 * * * * x",
                [(1, 5, "E306")],
                "steps ('/') are not supported by posix",
            ),
            (
                "0 0 1 jan * x",
                [(1, 7, "E306")],
                "month names ('jan') are not supported by posix",
            ),
            (
                "0 0 * * Mon-fri x",
                [(1, 9, "E306")],
                "day-of-week names ('Mon') are not supported by posix",
            ),
            (
                "0 0 * * 7 x",
                [(1, 9, "E304")],
                "day-of-week value 7 out of range 0-6",
            ),
            ("@daily x", [(1, 1, "E302")], "@daily is not supported by posix"),
            ("@reboot x", [(1, 1, "E302")], "@reboot is not supported by posix"),
            ("@foo x", [(1, 1, "E302")], "unknown special schedule '@foo'"),
            (
                "-0 0 * * * x",
                [(1, 1, "E306")],
                "'-' prefix (no logging) is not supported by posix",
            ),
            (
                "0~30 * * * * x",
                [(1, 2, "E306")],
                "random ranges ('~') are not supported by posix",
            ),
        ],
    )
    def test_unsupported_syntax(
        self, job: str, expected: list[tuple[int, int, str]], message: str
    ) -> None:
        assert issues(job, POSIX) == expected
        assert messages(job, POSIX) == [message]

    @pytest.mark.parametrize(
        ("text", "column"),
        [("MAILTO=root", 1), ("  PATH = /bin", 3), ("FOO=", 1)],
    )
    def test_no_environment(self, text: str, column: int) -> None:
        assert issues(text, POSIX) == [(1, column, "E201")]
        assert messages(text, POSIX) == ["environment assignments are not supported by posix"]

    def test_no_mailto_warnings(self) -> None:
        # MAILTO cannot be set, so there is no point in asking for it.
        assert lint("0 0 * * * x\n", overrides=Settings(dialect=POSIX)) == []

    def test_no_system_crontab(self) -> None:
        assert issues("0 0 * * * root x", POSIX, system=True) == [(1, 1, "E401")]
        assert messages("", POSIX, system=True) == [
            "posix has no system crontabs (with a user field)"
        ]

    def test_percent(self) -> None:
        assert issues("0 0 * * * date +%F", POSIX) == [(1, 17, "W501")]

    def test_missing_final_newline(self) -> None:
        assert issues("0 0 * * * x", POSIX, add_newline=False) == [(1, 12, "E102")]


class TestVixie:
    @pytest.mark.parametrize(
        "text",
        [
            "MAILTO=root\n*/5 9-17 * jan-jun mon-fri x\n",
            "MAILTO=a@example.com,b@example.com\n@daily x\n",
            "MAILTO=a+cron@example.com\n0 0 * * 7 x\n",
            "MAILTO=user=x/y\n@daily x\n",
            "MAILFROM=cron@example.com\nMAILTO=root\n",
            "MAILTO=root\n0 0 * * * -n x\n",
        ],
    )
    def test_clean(self, text: str) -> None:
        assert lint(text, overrides=Settings(dialect=VIXIE)) == []

    @pytest.mark.parametrize("name", ["CRON_TZ", "RANDOM_DELAY", "MLS_LEVEL"])
    def test_cronie_variables(self, name: str) -> None:
        assert issues(f"{name}=x", VIXIE) == [(1, 1, "W204")]
        assert messages(f"{name}=x", VIXIE) == [
            f"{name} is not supported by vixie: it is only passed to the environment of each job"
        ]

    @pytest.mark.parametrize(
        ("text", "column", "message"),
        [
            ("MAILTO=a b", 9, "MAILTO cannot contain ' ' in vixie"),
            ('MAILTO="a, b"', 11, "MAILTO cannot contain ' ' in vixie"),
            (
                "MAILTO=-root",
                8,
                "MAILTO must start with a letter or a digit in vixie",
            ),
            (
                "MAILTO=@host",
                8,
                "MAILTO must start with a letter or a digit in vixie",
            ),
            (
                "MAILTO=$USER",
                8,
                "MAILTO must start with a letter or a digit in vixie",
            ),
            ("MAILTO=a<b>", 9, "MAILTO cannot contain '<' in vixie"),
            (
                'MAILTO="root',
                8,
                "MAILTO must start with a letter or a digit in vixie",
            ),
            ("MAILTO=é", 8, "MAILTO must start with a letter or a digit in vixie"),
            ("MAILFROM=a;b", 11, "MAILFROM cannot contain ';' in vixie"),
        ],
    )
    def test_unsafe_mail_address(self, text: str, column: int, message: str) -> None:
        assert issues(text, VIXIE) == [(1, column, "E202")]
        assert messages(text, VIXIE) == [message]

    def test_random_delay_is_not_checked(self) -> None:
        assert issues("RANDOM_DELAY=forever", VIXIE) == [(1, 1, "W204")]

    @pytest.mark.parametrize(
        ("job", "expected"),
        [
            ("0 0 * * sat-sun x", [(1, 9, "W306")]),
            ("0 0 * * fri-0 x", [(1, 9, "W306")]),
            # Vixie cron ignores the field from '~' on, if what comes before is
            # valid, and rejects it otherwise.
            ("0~30 * * * * x", [(1, 2, "W307")]),
            ("7,1~30/2 * * * * x", [(1, 4, "W307")]),
            ("0 0 * jan~mar * x", [(1, 10, "W307")]),
            ("~30 * * * * x", [(1, 1, "E306")]),
            ("7,~30 * * * * x", [(1, 3, "E306")]),
            ("1-~30 * * * * x", [(1, 3, "E306")]),
            ("-0 0 * * * x", [(1, 1, "E306")]),
        ],
    )
    def test_errors(self, job: str, expected: list[tuple[int, int, str]]) -> None:
        assert issues(job, VIXIE) == expected

    def test_system(self) -> None:
        assert (
            lint("MAILTO=root\n0 0 * * * root x\n", overrides=Settings(dialect=VIXIE, system=True))
            == []
        )


def test_dialect_names_only_in_dialects_module() -> None:
    # The behavior of a dialect is described by the flags of its Dialect.
    names = re.compile("|".join(rf"\b{name}\b" for name in DIALECTS), re.IGNORECASE)
    sources = Path(__file__).parent.parent / "src" / "crontab_lint"
    for path in sources.rglob("*.py"):
        if path.name != "dialects.py":
            assert names.findall(path.read_text()) == [], path
