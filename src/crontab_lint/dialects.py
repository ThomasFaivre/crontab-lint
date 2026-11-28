"""Cron implementations and how their crontab syntax differs.

The behaviors below were checked against the POSIX.1-2024 ``crontab`` spec
and the source code of Debian's cron (Vixie cron with Debian patches), cronie
and BusyBox ``miscutils/crond.c``. The integration tests check them against the
versions installed by ``tests/integration/<dialect>.Dockerfile``.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum

SPECIAL_SCHEDULES = frozenset(
    ("reboot", "yearly", "annually", "monthly", "weekly", "daily", "midnight", "hourly")
)


class ReversedRange(Enum):
    """What a reversed range such as ``5-1`` means."""

    EMPTY = "empty"
    """Accepted, but matches nothing."""
    WRAP = "wrap"
    """Wraps around: ``5-59,0-1``."""


class MissingCommand(Enum):
    """What happens to a job without a command."""

    ERROR = "error"
    """crontab rejects it."""
    EMPTY = "empty"
    """Runs an empty command."""
    IGNORED = "ignored"
    """The line is ignored."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Dialect:
    """Syntax and behavior of a cron implementation."""

    name: str
    """Identifier used by ``--dialect`` and ``dialect=`` directives."""
    description: str
    """One-line description."""
    steps: bool = True
    """``*/5`` and ``1-10/2`` are supported."""
    names: bool = True
    """Month and day-of-week names (``jan``, ``mon``) are supported."""
    random: bool = False
    """cronie's random ranges (``0~30``) are supported."""
    tilde_ends_field: bool = False
    """Without random ranges, ``~`` ends the field and the rest of it is
    ignored, so that ``1~30`` is read as ``1``."""
    sunday_is_7: bool = True
    """Day-of-week 7 means Sunday; otherwise the maximum is 6."""
    specials: frozenset[str] = SPECIAL_SCHEDULES
    """Supported ``@`` schedules."""
    specials_option: str | None = None
    """Build option needed for the ``@`` schedules, if any, with its default."""
    reversed_range: ReversedRange = ReversedRange.EMPTY
    """Meaning of a reversed range."""
    range_to_sunday: bool = False
    """A range ending with 0 ends with Sunday (7), as in cronie's
    ``fri-sun``."""
    dom_step_from_zero: bool = False
    """``*/N`` in day-of-month counts from day 0, so that ``*/2`` matches
    even days. BusyBox steps over the day indexes 0-31, and index 0 matches no
    day."""
    day_fields_by_values: bool = False
    """A day field restricts the days unless it matches every value, rather
    than unless it starts with ``*``. Vixie cron and cronie set DOM_STAR or
    DOW_STAR on a leading ``*``, while BusyBox's ``FixDayDow()`` checks that
    every entry of the array of the field is set. The day-of-month array has 32
    entries: only ``*`` and a range wrapping around through 31 set entry 0,
    which no date matches, so a day-of-month field without them restricts the
    days."""
    dash_prefix: bool = False
    """A ``-`` before the schedule disables logging of the job."""
    command_options: bool = False
    """``-n`` before the command (mail only on error)."""
    environment: bool = True
    """``NAME=value`` lines are supported at all."""
    env_spaces: bool = True
    """Spaces are allowed around ``=`` and in the value."""
    env_strips_quotes: bool = True
    """Quotes around values are removed."""
    variables: frozenset[str] | None = None
    """Variables the implementation honors; others are ignored. ``None``
    means all are passed to the jobs."""
    passed_only: frozenset[str] = frozenset()
    """Variables that some implementations honor, but that this implementation
    only passes to the environment of each job."""
    build_dependent: Mapping[str, str] = field(default_factory=dict[str, str])
    """Variables honored or not depending on a build option, with the
    explanation."""
    mailto_chars: str | None = None
    """Characters allowed in MAILTO and MAILFROM (besides alphanumerics), or
    ``None`` if not checked."""
    mailto_checked_on_install: bool = True
    """crontab rejects other characters in MAILTO and MAILFROM. Otherwise
    cron only refuses to use the address when it sends the mail."""
    mailto_expands: bool = False
    """``$VAR`` is expanded in MAILTO and MAILFROM."""
    random_delay: bool = False
    """The RANDOM_DELAY variable is supported."""
    mails_by_default: bool = True
    """Job output is mailed to the owner when MAILTO is unset."""
    missing_command: MissingCommand = MissingCommand.ERROR
    """What happens to a job without a command."""
    percent: bool = True
    """``%`` in the command becomes a newline, the rest going to stdin."""
    hash_ends_line: bool = False
    """``#`` anywhere starts a comment, even in a command."""
    line_continuation: bool = False
    r"""A trailing ``\`` joins the next line."""
    final_newline: bool = True
    """A missing newline at end of file is an error."""
    system: bool = True
    """System crontabs (``/etc/crontab``, with a user field) exist."""
    max_entries: int | None = None
    """Maximum number of entries read, if limited."""


POSIX = Dialect(
    name="posix",
    description="portable subset of the POSIX crontab specification",
    steps=False,
    names=False,
    sunday_is_7=False,
    specials=frozenset(),
    environment=False,
    system=False,
)

VIXIE = Dialect(
    name="vixie",
    description="Vixie cron, as shipped by Debian and Ubuntu (package cron)",
    tilde_ends_field=True,
    passed_only=frozenset(("CRON_TZ", "RANDOM_DELAY", "MLS_LEVEL")),
    mailto_chars="@!:%-.,_+=/",
    missing_command=MissingCommand.EMPTY,
)

CRONIE = Dialect(
    name="cronie",
    description="cronie, as shipped by RHEL, Fedora, Arch and SUSE",
    random=True,
    range_to_sunday=True,
    dash_prefix=True,
    command_options=True,
    mailto_chars="@!:%-.,_+",
    mailto_checked_on_install=False,
    mailto_expands=True,
    random_delay=True,
)

BUSYBOX = Dialect(
    name="busybox",
    description="BusyBox crond, as found in Alpine and embedded systems",
    sunday_is_7=False,
    specials_option="FEATURE_CROND_SPECIAL_TIMES (enabled by default)",
    reversed_range=ReversedRange.WRAP,
    dom_step_from_zero=True,
    day_fields_by_values=True,
    env_spaces=False,
    env_strips_quotes=False,
    variables=frozenset(("MAILTO", "SHELL", "PATH")),
    build_dependent={
        # fork_job() doesn't pass it to set_env_vars(), unlike start_one_job().
        "PATH": "busybox ignores PATH when built with FEATURE_CROND_CALL_SENDMAIL "
        "(enabled by default)",
    },
    mails_by_default=False,
    # load_crontab() skips the lines with fewer than 6 words.
    missing_command=MissingCommand.IGNORED,
    percent=False,
    hash_ends_line=True,
    line_continuation=True,
    final_newline=False,
    system=False,
    # MAXLINES is 256 but the counter stops one short (root: 65534).
    max_entries=255,
)

DIALECTS = {d.name: d for d in (POSIX, VIXIE, CRONIE, BUSYBOX)}
DEFAULT_DIALECT = POSIX
