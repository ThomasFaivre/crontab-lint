import runpy
import sys

import pytest

from crontab_lint import __version__
from crontab_lint.cli import main


@pytest.mark.parametrize("option", ["-V", "--version"])
def test_version(option: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main([option])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_no_argument() -> None:
    assert main([]) == 0


def test_python_m(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["crontab-lint", "--version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("crontab_lint", run_name="__main__")
    assert exc.value.code == 0
