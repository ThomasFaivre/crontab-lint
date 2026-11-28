"""Checks of the dialects against the real cron implementations, in Docker.

These tests are slow and need Docker, so they only run when selected with
``uv run pytest -m docker``. Each dialect has an image built from the
``<dialect>.Dockerfile`` next to this file.
"""

import shutil
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from crontab_lint.diagnostics import Severity
from crontab_lint.dialects import DIALECTS
from crontab_lint.linter import Settings, lint

pytestmark = pytest.mark.docker

HERE = Path(__file__).parent

# Command running the daemon in the foreground.
DAEMONS = {
    "vixie": "cron -f",
    "cronie": "crond -n",
    "busybox": "crond -f",
}

Docker = Callable[..., str]


@pytest.fixture(scope="session")
def docker() -> Docker:
    """Return a function running a shell script in the image of a dialect."""
    if shutil.which("docker") is None:
        pytest.skip("docker is not installed")
    info = subprocess.run(["docker", "info"], capture_output=True, check=False)
    if info.returncode != 0:
        pytest.skip("the docker daemon is not reachable")

    built: set[str] = set()

    def run(dialect: str, script: str, **env: str) -> str:
        image = f"crontab-lint-test-{dialect}"
        if dialect not in built:
            dockerfile = HERE / f"{dialect}.Dockerfile"
            build = ["docker", "build", "-q", "-t", image, "-f", dockerfile, HERE]
            subprocess.run(build, capture_output=True, check=True)
            built.add(dialect)
        options = [arg for name, value in env.items() for arg in ("-e", f"{name}={value}")]
        command = ["docker", "run", "--rm", *options, image, "sh", "-c", script]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        return result.stdout

    return run


# Acceptance: cron's crontab command rejects exactly the lines with errors.

# Installs each line of $LINES alone, printing whether crontab installed it.
INSTALL_LINES = """
printf '%s\\n' "$LINES" | while IFS= read -r line; do
    if printf '%s\\n' "$line" | crontab - >/dev/null 2>&1; then
        echo installed
    else
        echo rejected
    fi
done
"""

LINES = [
    "0 0 * * * x",
    "0 0 * * * x\r",
    "\r",
    "# comment\r",
    "FOO=bar\r",
    "x",
    "0 0 * *",
    "0 0 * * *",
    "61 0 * * * x",
    "0 24 * * * x",
    "0 0 0 * * x",
    "0 0 32 * * x",
    "0 0 * 0 * x",
    "0 0 * 13 * x",
    "0 0 * * 7 x",
    "0 0 * * 8 x",
    "0 0 * jan,FEB Mon-fri x",
    "0 0 * foo * x",
    "0 0 1,,2 * * x",
    "0 0 1-5,3 * * x",
    "5-1 * * * * x",
    "0 0 * * fri-sun x",
    "1-10/2 * * * * x",
    "*/0 * * * * x",
    "5/2 * * * * x",
    "*/x * * * * x",
    "0~30 * * * * x",
    "7,1~30/2 * * * * x",
    "~30 * * * * x",
    "30~0 * * * * x",
    "-0 0 * * * x",
    "0 0 * * * -n x",
    "@daily x",
    "@reboot x",
    "@fortnightly x",
    "FOO=bar",
    "MAILTO=root",
    "MAILTO=-root",
    "MAILFROM=-root",
    "RANDOM_DELAY=x",
]


@pytest.fixture(scope="session")
def accepted(docker: Docker) -> dict[str, dict[str, bool]]:
    """For each dialect, whether its crontab command accepts each line."""

    def install(dialect: str) -> dict[str, bool]:
        output = docker(dialect, INSTALL_LINES, LINES="\n".join(LINES))
        results = output.split()
        assert len(results) == len(LINES)
        return {line: result == "installed" for line, result in zip(LINES, results, strict=True)}

    # BusyBox's crontab command copies the file without checking it.
    dialects = ["vixie", "cronie"]
    with ThreadPoolExecutor() as executor:
        return dict(zip(dialects, executor.map(install, dialects), strict=True))


@pytest.mark.parametrize("dialect", ["vixie", "cronie"])
@pytest.mark.parametrize("line", LINES)
def test_errors_match_crontab(
    accepted: dict[str, dict[str, bool]], dialect: str, line: str
) -> None:
    diagnostics = lint(f"{line}\n", overrides=Settings(dialect=DIALECTS[dialect]))
    errors = [d.code for d in diagnostics if d.severity is Severity.ERROR]
    assert accepted[dialect][line] == (errors == []), errors


# Schedule: the jobs run on the dates the linter expects.

# Dates on which the daemons run, with fake time.
DATES = {
    "2026-06-01": "Mon 1st",
    "2026-06-02": "Tue 2nd",
    "2026-06-03": "Wed 3rd",
    "2026-06-08": "Mon 8th",
    "2026-06-15": "Mon 15th",
    "2026-10-15": "Thu 15th",
}
EVERY_DATE = frozenset(DATES.values())


@dataclass(frozen=True)
class Schedule:
    """Day fields, with the dates they match and the dialects warning W301."""

    days: str  # day-of-month, month and day-of-week
    runs: dict[str, frozenset[str]]
    w301: frozenset[str] = frozenset()


def same(dates: str) -> dict[str, frozenset[str]]:
    """Return the same dates for all dialects."""
    return dict.fromkeys(DAEMONS, frozenset(dates.split(", ")))


SCHEDULES = [
    Schedule("* * 1", same("Mon 1st, Mon 8th, Mon 15th")),
    Schedule("15 * *", same("Mon 15th, Thu 15th")),
    Schedule("* * 0-6", dict.fromkeys(DAEMONS, EVERY_DATE)),
    Schedule("* * */2", same("Tue 2nd, Thu 15th")),
    Schedule(
        "15 * 1",
        same("Mon 1st, Mon 8th, Mon 15th, Thu 15th"),
        frozenset(DAEMONS),
    ),
    Schedule("1-31 * 1", dict.fromkeys(DAEMONS, EVERY_DATE), frozenset(DAEMONS)),
    # Vixie cron and cronie check whether the field starts with '*', BusyBox
    # whether it matches every day, and day 0 for the day of the month.
    Schedule(
        "*/2 * 1",
        {
            "vixie": frozenset({"Mon 1st", "Mon 15th"}),
            "cronie": frozenset({"Mon 1st", "Mon 15th"}),
            "busybox": frozenset({"Mon 1st", "Tue 2nd", "Mon 8th", "Mon 15th"}),
        },
        frozenset({"busybox"}),
    ),
    Schedule(
        "15 * 0-6",
        {
            "vixie": EVERY_DATE,
            "cronie": EVERY_DATE,
            "busybox": frozenset({"Mon 15th", "Thu 15th"}),
        },
        frozenset({"vixie", "cronie"}),
    ),
    # BusyBox counts the step from day 0.
    Schedule(
        "*/2 * *",
        {
            "vixie": frozenset({"Mon 1st", "Wed 3rd", "Mon 15th", "Thu 15th"}),
            "cronie": frozenset({"Mon 1st", "Wed 3rd", "Mon 15th", "Thu 15th"}),
            "busybox": frozenset({"Tue 2nd", "Mon 8th"}),
        },
    ),
]

# Starts the daemon at $START and prints the output of the jobs, once the
# sentinel job has run.
RUN_JOBS = """
printf '%s' "$CRONTAB" | crontab - || exit 1
faketime -f "@$START" $DAEMON >/dev/null 2>&1 &
tries=0
until grep -qx sentinel /tmp/out 2>/dev/null; do
    tries=$((tries + 1))
    [ $tries -gt 60 ] && exit 2
    sleep 1
done
sleep 2
cat /tmp/out
"""


@pytest.fixture(scope="session")
def runs(docker: Docker) -> dict[tuple[str, str], frozenset[str]]:
    """Return the dates on which each dialect runs each schedule."""
    jobs = [f"1 0 {s.days} echo {i} >> /tmp/out" for i, s in enumerate(SCHEDULES)]
    crontab = "\n".join(['MAILTO=""', "1 0 * * * echo sentinel >> /tmp/out", *jobs])

    def run(dialect: str, date: str) -> list[str]:
        script_env = {
            "CRONTAB": f"{crontab}\n",
            # 10 seconds before 00:01, so that the daemon is ready.
            "START": f"{date} 00:00:50",
            "DAEMON": DAEMONS[dialect],
        }
        return docker(dialect, RUN_JOBS, **script_env).split()

    keys = [(dialect, date) for dialect in DAEMONS for date in DATES]
    with ThreadPoolExecutor(len(keys)) as executor:
        outputs = executor.map(run, *zip(*keys, strict=True))
        ran = dict(zip(keys, outputs, strict=True))

    return {
        (dialect, schedule.days): frozenset(
            DATES[date] for date in DATES if str(i) in ran[dialect, date]
        )
        for dialect in DAEMONS
        for i, schedule in enumerate(SCHEDULES)
    }


@pytest.mark.parametrize("dialect", list(DAEMONS))
@pytest.mark.parametrize("schedule", SCHEDULES, ids=[s.days for s in SCHEDULES])
def test_schedule(
    runs: dict[tuple[str, str], frozenset[str]], dialect: str, schedule: Schedule
) -> None:
    assert runs[dialect, schedule.days] == schedule.runs[dialect]
    codes = [
        d.code
        for d in lint(f"1 0 {schedule.days} x\n", overrides=Settings(dialect=DIALECTS[dialect]))
    ]
    assert ("W301" in codes) == (dialect in schedule.w301), codes


# Portability: a crontab clean as POSIX works the same on every cron.

POSIX_CRONTAB = HERE.parent / "data" / "posix.crontab"

# Installs $CRONTAB, printing whether crontab installed it.
INSTALL = """
if printf '%s' "$CRONTAB" | crontab - >/dev/null 2>&1; then
    echo installed
else
    echo rejected
fi
"""

# Minutes at which the daemons run (UTC), with the indexes of the jobs of the
# POSIX crontab expected to run then.
POSIX_MINUTES = {
    "2026-06-01 02:30": {0},  # Monday
    "2026-06-01 04:00": {4},
    "2026-06-01 09:15": {2},
    "2026-06-07 09:15": set(),  # Sunday
    "2026-06-07 00:00": {3},
    "2026-10-01 03:00": {1},
    "2026-10-15 03:00": set(),
}


def posix_schedules() -> list[str]:
    """Return the time fields of the jobs of the POSIX crontab."""
    lines = POSIX_CRONTAB.read_text().splitlines()
    return [" ".join(line.split()[:5]) for line in lines if line and not line.startswith("#")]


def test_posix_crontab_is_clean() -> None:
    text = POSIX_CRONTAB.read_text()
    assert lint(text, overrides=Settings(dialect=DIALECTS["posix"])) == []


# BusyBox's crontab command copies the file without checking it.
@pytest.mark.parametrize("dialect", ["vixie", "cronie"])
def test_posix_crontab_installs(docker: Docker, dialect: str) -> None:
    assert docker(dialect, INSTALL, CRONTAB=POSIX_CRONTAB.read_text()).split() == ["installed"]


@pytest.fixture(scope="session")
def posix_runs(docker: Docker) -> dict[tuple[str, str], set[int]]:
    """Return the jobs of the POSIX crontab that each dialect runs at each minute."""
    jobs = [f"{fields} echo {i} >> /tmp/out" for i, fields in enumerate(posix_schedules())]

    def run(dialect: str, minute: str) -> set[int]:
        moment = datetime.fromisoformat(minute)
        sentinel = f"{moment.minute} {moment.hour} * * * echo sentinel >> /tmp/out"
        # 10 seconds before the minute, so that the daemon is ready.
        start = moment - timedelta(seconds=10)
        script_env = {
            "CRONTAB": "\n".join([sentinel, *jobs, ""]),
            "START": start.strftime("%Y-%m-%d %H:%M:%S"),
            "DAEMON": DAEMONS[dialect],
        }
        output = docker(dialect, RUN_JOBS, **script_env).split()
        return {int(word) for word in output if word != "sentinel"}

    keys = [(dialect, minute) for dialect in DAEMONS for minute in POSIX_MINUTES]
    with ThreadPoolExecutor(len(keys)) as executor:
        outputs = executor.map(run, *zip(*keys, strict=True))
        return dict(zip(keys, outputs, strict=True))


@pytest.mark.parametrize("dialect", list(DAEMONS))
@pytest.mark.parametrize("minute", list(POSIX_MINUTES))
def test_posix_schedule(
    posix_runs: dict[tuple[str, str], set[int]], dialect: str, minute: str
) -> None:
    assert posix_runs[dialect, minute] == POSIX_MINUTES[minute]
