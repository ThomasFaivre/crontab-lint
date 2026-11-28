import io
import runpy
import sys
from pathlib import Path

import pytest

from crontab_lint import __version__
from crontab_lint.cli import EXIT_ISSUES, EXIT_OK, EXIT_USAGE
from crontab_lint.cli import main as _main
from crontab_lint.dialects import DIALECTS
from crontab_lint.rules import RULES

DATA = Path(__file__).parent / "data"


def main(argv: list[str], stdin: io.BytesIO | None = None) -> int:
    """Run the CLI as Vixie cron, which supports MAILTO, unlike the default."""
    return _main(["--dialect", "vixie", *argv], stdin=stdin)


CLEAN = b"MAILTO=root\n0 0 * * * /usr/bin/backup\n"
BROKEN = b"MAILTO=root\n61 0 * * * /usr/bin/backup\n"
WARNS = b"0 0 * * * /usr/bin/backup\n"
# The output for BROKEN, after the name of the source and its colon.
BROKEN_OUT = "2:1: E304: minute value 61 out of range 0-59\n"
# Values that --disable and --enable reject.
UNKNOWN_CODES = ["W999", "X101", "W201,x", "", "W201,"]


def stdin(data: bytes) -> io.BytesIO:
    return io.BytesIO(data)


@pytest.fixture
def clean_file(tmp_path: Path) -> Path:
    path = tmp_path / "clean.crontab"
    path.write_bytes(CLEAN)
    return path


@pytest.fixture
def broken_file(tmp_path: Path) -> Path:
    path = tmp_path / "broken.crontab"
    path.write_bytes(BROKEN)
    return path


@pytest.mark.parametrize("option", ["-V", "--version"])
def test_version(option: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main([option])
    assert exc.value.code == EXIT_OK
    assert capsys.readouterr().out.strip() == __version__


def test_unknown_option_is_usage_error(
    clean_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--nope", str(clean_file)])
    assert exc.value.code == EXIT_USAGE
    assert "unrecognized arguments: --nope" in capsys.readouterr().err


class TestExitCode:
    def test_clean(self, clean_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([str(clean_file)]) == EXIT_OK
        assert capsys.readouterr().out == ""

    def test_error(self, broken_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([str(broken_file)]) == EXIT_ISSUES
        assert capsys.readouterr().out == f"{broken_file}:{BROKEN_OUT}"

    def test_warning_only(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([], stdin=stdin(WARNS)) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:1:1: W201: MAILTO is not set: job output is mailed to the crontab owner\n"
        )

    def test_missing_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        missing = tmp_path / "missing"
        assert main([str(missing)]) == EXIT_USAGE
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"crontab-lint: {missing}: No such file or directory\n"

    def test_directory(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([str(tmp_path)]) == EXIT_USAGE
        assert capsys.readouterr().err == f"crontab-lint: {tmp_path}: Is a directory\n"

    def test_invalid_utf8(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = tmp_path / "latin1.crontab"
        path.write_bytes(b"MAILTO=root\n0 0 * * * echo caf\xe9\n")
        assert main([str(path)]) == EXIT_USAGE
        assert capsys.readouterr().err == f"crontab-lint: {path}: not valid UTF-8\n"

    def test_io_error_wins_over_issues(
        self,
        broken_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert main([str(broken_file), str(tmp_path / "missing")]) == EXIT_USAGE
        assert capsys.readouterr().out == f"{broken_file}:{BROKEN_OUT}"
        # Files after the unreadable one are still linted.
        assert main([str(tmp_path / "missing"), str(broken_file)]) == EXIT_USAGE
        assert capsys.readouterr().out == f"{broken_file}:{BROKEN_OUT}"


class TestInput:
    # W105 reports the first carriage return, W104 the one ending the job.
    CRLF_OUT = (
        "{0}:1:12: W105: carriage return at the end of the line (DOS line ending): use Unix "
        "line endings\n"
        "{0}:2:26: W104: carriage return at the end of the line (DOS line ending): cron keeps "
        "it at the end of the command\n"
    )

    def test_stdin_by_default(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([], stdin=stdin(BROKEN)) == EXIT_ISSUES
        assert capsys.readouterr().out == f"<stdin>:{BROKEN_OUT}"

    def test_stdin_dash(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["-"], stdin=stdin(BROKEN)) == EXIT_ISSUES
        assert capsys.readouterr().out == f"<stdin>:{BROKEN_OUT}"

    def test_stdin_clean(self) -> None:
        assert main(["-"], stdin=stdin(CLEAN)) == EXIT_OK

    def test_empty_stdin(self) -> None:
        assert main([], stdin=stdin(b"")) == EXIT_OK

    def test_real_stdin(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fake = io.TextIOWrapper(io.BytesIO(BROKEN))
        monkeypatch.setattr(sys, "stdin", fake)
        assert main([]) == EXIT_ISSUES
        assert capsys.readouterr().out == f"<stdin>:{BROKEN_OUT}"

    def test_stdin_keeps_crlf(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([], stdin=stdin(CLEAN.replace(b"\n", b"\r\n"))) == EXIT_ISSUES
        assert capsys.readouterr().out == self.CRLF_OUT.format("<stdin>")

    def test_file_keeps_crlf(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = tmp_path / "dos.crontab"
        path.write_bytes(CLEAN.replace(b"\n", b"\r\n"))
        assert main([str(path)]) == EXIT_ISSUES
        assert capsys.readouterr().out == self.CRLF_OUT.format(path)

    def test_invalid_utf8_stdin(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([], stdin=stdin(b"\xff\n")) == EXIT_USAGE
        assert capsys.readouterr().err == "crontab-lint: <stdin>: not valid UTF-8\n"

    def test_multiple_files(
        self,
        clean_file: Path,
        broken_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert main([str(clean_file), "-", str(broken_file)], stdin=stdin(WARNS)) == EXIT_ISSUES
        lines = capsys.readouterr().out.splitlines()
        assert [line.split(":")[0] for line in lines] == ["<stdin>", str(broken_file)]

    def test_all_clean(self, clean_file: Path) -> None:
        assert main([str(clean_file), str(clean_file)]) == EXIT_OK


class TestSystem:
    SYSTEM = b"MAILTO=root\n0 0 * * * root /usr/bin/backup\n"
    USER = b"MAILTO=root\n0 0 * * * /bin/x\n"

    def test_system_flag(self) -> None:
        assert main(["--system"], stdin=stdin(self.SYSTEM)) == EXIT_OK

    def test_user_line_in_system_crontab(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["--system"], stdin=stdin(self.USER)) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:11: E403: invalid user name '/bin/x'\n"
            "<stdin>:2:17: W503: missing command: vixie runs an empty "
            "command\n"
        )

    def test_user_mode_by_default(self) -> None:
        # This crontab gets E403 and W503 in system mode.
        assert main([], stdin=stdin(self.USER)) == EXIT_OK


def _data_files(kind: str) -> list[str]:
    names = sorted(path.name for path in DATA.glob("*.crontab"))
    return [name for name in names if ("-broken" in name) == (kind == "broken")]


def _options(name: str) -> list[str]:
    # The dialect comes from the directive in the file.
    return ["--system"] if "-system" in name else []


class TestDataFiles:
    """Sample crontabs: ``<dialect>[-system][-broken].crontab``."""

    def test_every_dialect_has_samples(self) -> None:
        clean = {name.partition(".")[0].partition("-")[0] for name in _data_files("clean")}
        broken = {name.partition("-")[0] for name in _data_files("broken")}
        assert clean == broken == set(DIALECTS)

    @pytest.mark.parametrize("name", _data_files("clean"))
    def test_clean(self, name: str, capsys: pytest.CaptureFixture[str]) -> None:
        assert _main([*_options(name), str(DATA / name)]) == EXIT_OK
        assert capsys.readouterr().out == ""

    @pytest.mark.parametrize("name", _data_files("broken"))
    def test_broken(self, name: str, capsys: pytest.CaptureFixture[str]) -> None:
        path = DATA / name
        expected = path.with_suffix(".out").read_text()
        assert _main([*_options(name), str(path)]) == EXIT_ISSUES
        assert capsys.readouterr().out.replace(f"{path}:", "") == expected

    @pytest.mark.parametrize("name", [n for n in _data_files("clean") if not n.startswith("posix")])
    def test_clean_files_are_not_posix(self, name: str) -> None:
        # --dialect wins over the directive in the file.
        assert _main(["--dialect", "posix", str(DATA / name)]) == EXIT_ISSUES

    def test_system_file_as_user_crontab(self) -> None:
        # Valid either way: in a user crontab the user field is part of the command.
        assert _main([str(DATA / "vixie-system.crontab")]) == EXIT_OK

    def test_user_file_as_system_crontab(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert _main(["--system", str(DATA / "vixie.crontab")]) == EXIT_ISSUES
        codes = [line.split(": ")[1] for line in capsys.readouterr().out.splitlines()]
        # The user fields are commands, and "@reboot cmd" has no command left.
        assert set(codes) == {"E403", "W503"}


@pytest.mark.usefixtures("retired_rules")
class TestRetiredRules:
    def test_deprecated(self, capsys: pytest.CaptureFixture[str]) -> None:
        options = ["--dialect", "cronie", "--disable", "W208"]
        assert _main(options, stdin=stdin(b"MAILTO=root\nRANDOM_DELAY=x\n")) == EXIT_ISSUES
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == (
            "<command line>:0:0: W902: W208 will be replaced by W299: "
            "deprecated since 1.3, obsolete in 2.0\n"
        )

    def test_deprecated_disabled(self, capsys: pytest.CaptureFixture[str]) -> None:
        options = ["--dialect", "cronie", "--disable", "W208,W902"]
        assert _main(options, stdin=stdin(b"MAILTO=root\nRANDOM_DELAY=x\n")) == EXIT_OK
        assert capsys.readouterr().err == ""

    def test_obsolete(self, clean_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as exc:
            _main(["--disable", "E298", str(clean_file)])
        assert exc.value.code == EXIT_USAGE
        assert (
            "use W203 instead of E298: deprecated since 1.3, obsolete since 2.0"
            in capsys.readouterr().err
        )

    def test_listed(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert _main(["--list-rules"]) == EXIT_OK
        listed = capsys.readouterr().out.splitlines()
        # All the rules, including the fixture's.
        assert [line.split()[0] for line in listed] == list(RULES)
        retired = ("W207", "W208", "W299", "E298", "E299")
        assert [line for line in listed if line.startswith(retired)] == [
            "W207  warning  environment variables: MAILTO or MAILFROM contains characters "
            "cron refuses to mail with (to be removed: deprecated since 1.3)",
            "W208  warning  environment variables: RANDOM_DELAY is not a number of "
            "minutes from 0 to 1440 (to be replaced by W299: deprecated since 1.3, "
            "obsolete in 2.0)",
            "W299  warning  environment variables: replacement of W208",
            "E298  error    environment variables: replaced by W203 (replaced by W203: "
            "deprecated since 1.3, obsolete since 2.0)",
            "E299  error    environment variables: no longer reported (obsolete since 2.0)",
        ]


def test_python_m(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["crontab-lint", "--version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("crontab_lint", run_name="__main__")
    assert exc.value.code == EXIT_OK


class TestDialect:
    POSIX_ONLY = b"0 0 * * * /usr/bin/backup\n"
    CRONIE_ONLY = b"MAILTO=root\n0~30 * * * * /usr/bin/backup\n"

    def test_default_is_posix(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert _main([], stdin=stdin(self.POSIX_ONLY)) == EXIT_OK
        assert capsys.readouterr().out == ""
        assert _main([], stdin=stdin(CLEAN)) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:1:1: E201: environment assignments are not supported by posix\n"
        )

    @pytest.mark.parametrize(
        ("dialect", "status"),
        [
            ("posix", EXIT_ISSUES),
            ("vixie", EXIT_ISSUES),
            ("cronie", EXIT_OK),
            ("busybox", EXIT_ISSUES),
        ],
    )
    def test_choice(self, dialect: str, status: int) -> None:
        assert _main(["--dialect", dialect], stdin=stdin(self.CRONIE_ONLY)) == status

    def test_unknown(self, clean_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as exc:
            _main(["--dialect", "systemd", str(clean_file)])
        assert exc.value.code == EXIT_USAGE
        assert "invalid choice: 'systemd'" in capsys.readouterr().err

    def test_command_line_wins(self, capsys: pytest.CaptureFixture[str]) -> None:
        text = b"# crontab-lint: dialect=cronie\n" + self.CRONIE_ONLY
        assert _main([], stdin=stdin(text)) == EXIT_OK
        assert capsys.readouterr().out == ""
        assert _main(["--dialect", "vixie"], stdin=stdin(text)) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:3:2: W307: vixie ignores the minute field from '~' on: '0~30' is read as '0'\n"
        )

    def test_system_needs_a_dialect_with_system_crontabs(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert _main(["--system"], stdin=stdin(b"0 0 * * * root x\n")) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:1:1: E401: posix has no system crontabs (with a user field)\n"
        )


class TestDisable:
    def test_disable(self) -> None:
        assert main(["--disable", "W201"], stdin=stdin(WARNS)) == EXIT_OK

    def test_prefix(self) -> None:
        assert main(["--disable", "W"], stdin=stdin(WARNS)) == EXIT_OK
        assert main(["--disable", "E"], stdin=stdin(WARNS)) == EXIT_ISSUES

    def test_list_and_repeat(self) -> None:
        text = WARNS + b"61 * * * * x %\n"
        assert main(["--disable", "W201,W501"], stdin=stdin(text)) == EXIT_ISSUES
        assert main(["--disable", "W201,W501", "--disable", "E3"], stdin=stdin(text)) == EXIT_OK

    @pytest.mark.parametrize("value", UNKNOWN_CODES)
    def test_unknown(
        self, value: str, clean_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["--disable", value, str(clean_file)])
        assert exc.value.code == EXIT_USAGE
        assert "unknown rule code or prefix" in capsys.readouterr().err

    def test_wins_over_directive(self) -> None:
        text = b"# crontab-lint: enable=W201\n" + WARNS
        assert main(["--disable", "W201"], stdin=stdin(text)) == EXIT_OK


class TestEnable:
    TEXT = b"# crontab-lint: disable=W201\n" + WARNS

    def test_wins_over_directive(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main([], stdin=stdin(self.TEXT)) == EXIT_OK
        assert capsys.readouterr().out == ""
        assert main(["--enable", "W201"], stdin=stdin(self.TEXT)) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:1: W201: MAILTO is not set: job output is mailed to the crontab owner\n"
        )

    def test_prefix(self) -> None:
        assert main(["--enable", "W"], stdin=stdin(self.TEXT)) == EXIT_ISSUES
        assert main(["--enable", "E"], stdin=stdin(self.TEXT)) == EXIT_OK

    @pytest.mark.parametrize(
        ("argv", "status"),
        [
            (["--disable", "W", "--enable", "W201"], EXIT_ISSUES),
            (["--enable", "W201", "--disable", "W"], EXIT_OK),
            (["--disable", "W201", "--enable", "W201", "--disable", "W2"], EXIT_OK),
            (["--disable", "W2", "--enable", "W201,W202"], EXIT_ISSUES),
        ],
    )
    def test_last_wins(self, argv: list[str], status: int) -> None:
        assert main(argv, stdin=stdin(WARNS)) == status

    @pytest.mark.parametrize("value", UNKNOWN_CODES)
    def test_unknown(
        self, value: str, clean_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["--enable", value, str(clean_file)])
        assert exc.value.code == EXIT_USAGE
        assert "unknown rule code or prefix" in capsys.readouterr().err


def test_list_rules(capsys: pytest.CaptureFixture[str]) -> None:
    assert _main(["--list-rules"]) == EXIT_OK
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == list(RULES)
    assert lines[0] == (
        "E101  error    file and line structure: line is neither a job, an "
        "environment assignment nor a comment"
    )
    assert lines[list(RULES).index("N201")] == (
        "N201  note     environment variables: variable honored or not depending "
        "on how cron was built"
    )
    assert "W501  warning  command: unescaped '%' in command" in "\n".join(lines)


def test_style_is_an_issue(capsys: pytest.CaptureFixture[str]) -> None:
    text = b"MAILTO=root\n*/1 * * * * x\n"
    assert main([], stdin=stdin(text)) == EXIT_ISSUES
    assert capsys.readouterr().out == (
        "<stdin>:2:3: S301: useless step: '*/1' is the same as '*'\n"
    )
    assert main(["--disable", "S"], stdin=stdin(text)) == EXIT_OK
