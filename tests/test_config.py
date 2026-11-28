import io
import re
import tomllib
from pathlib import Path
from typing import BinaryIO

import pytest

from crontab_lint.cli import EXIT_ISSUES, EXIT_OK, EXIT_USAGE, main
from crontab_lint.config import (
    Config,
    ConfigError,
    TomlValue,
    find_config,
    load_config,
    search_start,
    user_config,
)
from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import CRONIE, VIXIE
from crontab_lint.directives import Operation
from crontab_lint.linter import Settings
from crontab_lint.rules import RULES

# W201 on line 1: MAILTO is not set (vixie).
JOB = b"0 0 * * * x\n"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def run(argv: list[str], data: bytes = JOB) -> int:
    return main(argv, stdin=io.BytesIO(data))


class TestFind:
    def test_none(self, tmp_path: Path) -> None:
        assert find_config(tmp_path).path is None

    def test_parent_directory(self, tmp_path: Path) -> None:
        path = write(tmp_path / "crontab-lint.toml", "")
        assert find_config(tmp_path / "a" / "b").path == path

    @pytest.mark.parametrize(
        ("names", "found"),
        [
            (["crontab-lint.toml", ".crontab-lint.toml"], "crontab-lint.toml"),
            ([".crontab-lint.toml", "pyproject.toml"], ".crontab-lint.toml"),
        ],
    )
    def test_order(self, tmp_path: Path, names: list[str], found: str) -> None:
        for name in names:
            write(tmp_path / name, "[tool.crontab-lint]\n" if name == "pyproject.toml" else "")
        assert find_config(tmp_path).path == tmp_path / found

    def test_pyproject_with_table(self, tmp_path: Path) -> None:
        path = write(tmp_path / "pyproject.toml", "[tool.crontab-lint]\n")
        assert find_config(tmp_path).path == path

    @pytest.mark.parametrize(
        "text", ["", "[tool.ruff]\n", "tool = 1\n", "[tool]\ncrontab-lint = 1\n"]
    )
    def test_pyproject_without_table(self, tmp_path: Path, text: str) -> None:
        # It does not stop the search: the parent's file applies.
        path = write(tmp_path / "crontab-lint.toml", "")
        write(tmp_path / "sub" / "pyproject.toml", text)
        assert find_config(tmp_path / "sub").path == path

    def test_closest_wins(self, tmp_path: Path) -> None:
        write(tmp_path / "crontab-lint.toml", "")
        path = write(tmp_path / "sub" / ".crontab-lint.toml", "")
        assert find_config(tmp_path / "sub").path == path

    @pytest.mark.parametrize(("root", "is_dir"), [(".git", True), (".git", False), (".hg", True)])
    def test_project_root_stops(self, tmp_path: Path, root: str, is_dir: bool) -> None:
        # A .git file is found in git worktrees and submodules.
        write(tmp_path / "crontab-lint.toml", "")
        if is_dir:
            (tmp_path / "repo" / root).mkdir(parents=True)
        else:
            write(tmp_path / "repo" / root, "gitdir: elsewhere\n")
        assert find_config(tmp_path / "repo" / "sub").path is None

    def test_project_root_is_searched(self, tmp_path: Path) -> None:
        path = write(tmp_path / "repo" / "crontab-lint.toml", "")
        (tmp_path / "repo" / ".git").mkdir()
        assert find_config(tmp_path / "repo" / "sub").path == path

    def test_user_fallback(self, tmp_path: Path) -> None:
        user = write(tmp_path / "xdg" / "crontab-lint.toml", "")
        assert find_config(tmp_path / "project").path == user
        path = write(tmp_path / "project" / "crontab-lint.toml", "")
        assert find_config(tmp_path / "project").path == path

    @pytest.mark.parametrize("xdg", [None, ""])
    def test_user_default_location(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, xdg: str | None
    ) -> None:
        if xdg is None:
            monkeypatch.delenv("XDG_CONFIG_HOME")
        else:
            monkeypatch.setenv("XDG_CONFIG_HOME", xdg)
        monkeypatch.setenv("HOME", str(tmp_path / "home"))
        assert user_config() == tmp_path / "home" / ".config" / "crontab-lint.toml"

    def test_broken_pyproject(self, tmp_path: Path) -> None:
        write(tmp_path / "pyproject.toml", "[tool\n")
        with pytest.raises(ConfigError, match=r"pyproject\.toml: "):
            find_config(tmp_path)


class TestSearchStart:
    def test_stdin(self, tmp_path: Path) -> None:
        assert search_start(["-"]) == tmp_path

    def test_file(self, tmp_path: Path) -> None:
        assert search_start(["a/b/c.crontab"]) == tmp_path / "a" / "b"

    def test_common_directory(self, tmp_path: Path) -> None:
        files = [str(tmp_path / "a" / "b" / "x"), str(tmp_path / "a" / "c" / "y")]
        assert search_start(files) == tmp_path / "a"

    def test_file_and_stdin(self, tmp_path: Path) -> None:
        assert search_start(["a/b/x", "-"]) == tmp_path


class TestLoad:
    def test_settings(self, tmp_path: Path) -> None:
        path = write(
            tmp_path / "crontab-lint.toml",
            'dialect = "cronie"\nsystem = true\nenable = ["W201"]\ndisable = ["W2", "S"]\n',
        )
        # The disables come first, so that the enables win.
        rules = (Operation("W2", True), Operation("S", True), Operation("W201", False))
        assert load_config(path) == Config(path, Settings(CRONIE, True, rules))

    def test_empty(self, tmp_path: Path) -> None:
        path = write(tmp_path / "crontab-lint.toml", "")
        assert load_config(path) == Config(path)

    def test_pyproject(self, tmp_path: Path) -> None:
        path = write(tmp_path / "pyproject.toml", '[tool.crontab-lint]\ndialect = "vixie"\n')
        assert load_config(path) == Config(path, Settings(VIXIE))

    def test_pyproject_without_table(self, tmp_path: Path) -> None:
        path = write(tmp_path / "pyproject.toml", "[project]\n")
        assert load_config(path) == Config(path)

    @pytest.mark.usefixtures("retired_rules")
    def test_deprecated_rule(self, tmp_path: Path) -> None:
        path = write(tmp_path / "crontab-lint.toml", 'disable = ["W208"]\n')
        config = load_config(path)
        assert config.settings.rules == (Operation("W208", True), Operation("W299", True))
        message = "W208 will be replaced by W299: deprecated since 1.3, obsolete in 2.0"
        assert config.diagnostics == (Diagnostic(RULES["W902"], 0, 0, message),)

    @pytest.mark.usefixtures("retired_rules")
    def test_obsolete_rule(self, tmp_path: Path) -> None:
        path = write(tmp_path / "crontab-lint.toml", 'enable = ["E298"]\n')
        message = "use W203 instead of E298: deprecated since 1.3, obsolete since 2.0 in enable"
        with pytest.raises(ConfigError, match=re.escape(message)):
            load_config(path)

    @pytest.mark.parametrize(
        ("text", "message"),
        [
            ("[x\n", "Expected ']'"),
            (
                "bogus = 1\n",
                "unknown key 'bogus' (expected one of: dialect, system, verbose, disable, enable)",
            ),
            ('dialect = "systemd"\n', "dialect must be one of: posix, vixie, cronie, busybox"),
            ("dialect = 1\n", "dialect must be one of"),
            ('system = "yes"\n', "system must be true or false"),
            ("verbose = 1\n", "verbose must be true or false"),
            ('disable = "W201"\n', "disable must be a list of rule codes or prefixes"),
            ("enable = [1]\n", "enable must be a list of rule codes or prefixes"),
            ('disable = ["W999"]\n', "unknown rule code or prefix 'W999' in disable"),
        ],
    )
    def test_invalid(self, tmp_path: Path, text: str, message: str) -> None:
        path = write(tmp_path / "crontab-lint.toml", text)
        with pytest.raises(ConfigError, match=rf"^{path}: .*") as exc:
            load_config(path)
        assert message in str(exc.value)

    def test_missing(self, tmp_path: Path) -> None:
        with pytest.raises(ConfigError, match="No such file or directory"):
            load_config(tmp_path / "missing.toml")

    def test_search(self, tmp_path: Path) -> None:
        path = write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\n')
        crontab = str(tmp_path / "a" / "x.crontab")
        assert load_config(files=[crontab]) == Config(path, Settings(VIXIE))

    def test_pyproject_read_once(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        write(tmp_path / "pyproject.toml", '[tool.crontab-lint]\ndialect = "vixie"\n')
        reads: list[str] = []
        load = tomllib.load

        def counting_load(file: BinaryIO) -> dict[str, TomlValue]:
            reads.append(file.name)
            return load(file)

        monkeypatch.setattr(tomllib, "load", counting_load)
        assert load_config().settings == Settings(VIXIE)
        assert reads == [str(tmp_path / "pyproject.toml")]


class TestCli:
    """The configuration file is overridden by directives, then by the command line."""

    def test_disable(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\ndisable = ["W201"]\n')
        assert run([]) == EXIT_OK
        assert capsys.readouterr().out == ""

    def test_directive_wins(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\ndisable = ["W201"]\n')
        assert run([], b"# crontab-lint: enable=W201\n" + JOB) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:1: W201: MAILTO is not set: job output is mailed to the crontab owner\n"
        )

    def test_command_line_wins(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\n')
        data = b"# crontab-lint: disable=W201\n" + JOB
        assert run(["--enable", "W201"], data) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:1: W201: MAILTO is not set: job output is mailed to the crontab owner\n"
        )

    def test_dialect(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "cronie"\n')
        data = b"MAILTO=root\n0~30 * * * * x\n"
        assert run([], data) == EXIT_OK
        assert capsys.readouterr().out == ""
        # A directive, then --dialect, override it.
        assert run([], b"# crontab-lint: dialect=vixie\n" + data) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:3:2: W307: vixie ignores the minute field from '~' on: '0~30' is read as '0'\n"
        )
        assert run(["--dialect", "vixie"], data) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:2: W307: vixie ignores the minute field from '~' on: '0~30' is read as '0'\n"
        )

    def test_system(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\nsystem = true\n')
        # The command is a user name in a system crontab.
        data = b"MAILTO=root\n0 0 * * * /bin/x\n"
        assert run([], data) == EXIT_ISSUES
        assert capsys.readouterr().out == (
            "<stdin>:2:11: E403: invalid user name '/bin/x'\n"
            "<stdin>:2:17: W503: missing command: vixie runs an empty command\n"
        )
        assert run(["--no-system"], data) == EXIT_OK

    def test_explicit(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        # The one found from the current directory is ignored.
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\n')
        path = write(tmp_path / "elsewhere" / "any.toml", 'dialect = "vixie"\ndisable = ["W"]\n')
        assert run(["--config", str(path)]) == EXIT_OK
        assert capsys.readouterr().out == ""

    def test_directory_of_the_files(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # Not the one of the current directory.
        write(tmp_path / "crontab-lint.toml", "bogus = 1\n")
        write(tmp_path / "project" / "crontab-lint.toml", 'dialect = "vixie"\ndisable = ["W201"]\n')
        crontab = tmp_path / "project" / "a.crontab"
        crontab.write_bytes(JOB)
        assert run([str(crontab)]) == EXIT_OK
        assert capsys.readouterr().out == ""

    def test_verbose(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert run(["--verbose", "--dialect", "vixie"], b"MAILTO=root\n") == EXIT_OK
        assert capsys.readouterr().err == "crontab-lint: using no configuration file\n"
        path = write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\n')
        assert run(["-v"], b"MAILTO=root\n") == EXIT_OK
        assert capsys.readouterr().err == f"crontab-lint: using configuration from {path}\n"

    def test_verbose_setting(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\nverbose = true\n')
        assert run([], b"MAILTO=root\n") == EXIT_OK
        assert capsys.readouterr().err == f"crontab-lint: using configuration from {path}\n"
        assert run(["--no-verbose"], b"MAILTO=root\n") == EXIT_OK
        assert capsys.readouterr().err == ""

    def test_invalid(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = write(tmp_path / "crontab-lint.toml", "bogus = 1\n")
        assert run([]) == EXIT_USAGE
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith(f"crontab-lint: {path}: unknown key 'bogus'")

    @pytest.mark.usefixtures("retired_rules")
    def test_deprecated_rule(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        path = write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\ndisable = ["W208"]\n')
        assert run([], b"MAILTO=root\n") == EXIT_ISSUES
        warning = (
            f"{path}:0:0: W902: W208 will be replaced by W299: "
            "deprecated since 1.3, obsolete in 2.0\n"
        )
        assert capsys.readouterr().err == warning

    @pytest.mark.usefixtures("retired_rules")
    @pytest.mark.parametrize(
        ("disable", "options"),
        [('["W208", "W902"]', []), ('["W208"]', ["--disable", "W902"])],
    )
    def test_deprecated_rule_disabled(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str], disable: str, options: list[str]
    ) -> None:
        write(tmp_path / "crontab-lint.toml", f'dialect = "vixie"\ndisable = {disable}\n')
        assert run(options, b"MAILTO=root\n") == EXIT_OK
        assert capsys.readouterr().err == ""

    @pytest.mark.usefixtures("retired_rules")
    def test_deprecated_rule_enabled_again(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write(tmp_path / "crontab-lint.toml", 'dialect = "vixie"\ndisable = ["W902"]\n')
        assert run(["--enable", "W902", "--disable", "W208"], b"MAILTO=root\n") == EXIT_ISSUES
        assert capsys.readouterr().err == (
            "<command line>:0:0: W902: W208 will be replaced by W299: "
            "deprecated since 1.3, obsolete in 2.0\n"
        )
