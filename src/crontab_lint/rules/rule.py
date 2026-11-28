"""The rules: their codes, their kinds and their status."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum
from typing import TypeVar, assert_never

from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.dialects import Dialect


class CheckNode:
    """A node of the parsed crontab, which the checks read."""

    __slots__ = ()


class ParseNode:
    """What a parser is about to read, which the parse rules read."""

    __slots__ = ()


CheckNodeT = TypeVar("CheckNodeT", bound=CheckNode)
ParseNodeT = TypeVar("ParseNodeT", bound=ParseNode)

CLASSES = {
    "1": "file and line structure",
    "2": "environment variables",
    "3": "schedule",
    "4": "user field",
    "5": "command",
    "9": "linter directives",
}

SEVERITIES = {
    "E": Severity.ERROR,
    "W": Severity.WARNING,
    "N": Severity.NOTE,
    "S": Severity.STYLE,
}
"""The severity of each first letter of a rule code."""


class Status(Enum):
    """Where a rule is in its life: a code is never removed nor reused."""

    ACTIVE = "active"
    """Reported."""
    DEPRECATED = "deprecated"
    """Still reported, to be removed or replaced."""
    OBSOLETE = "obsolete"
    """No longer reported."""


@dataclass(frozen=True, slots=True)
class Rule:
    """A lint rule."""

    code: str
    """Stable rule identifier, e.g. ``E201``."""
    summary: str
    """One-line description."""
    status: Status = Status.ACTIVE
    """Whether the rule is active, deprecated or obsolete."""
    replaced_by: str | None = None
    """For a deprecated or obsolete rule, the rule reporting the same
    problems instead, if any."""
    deprecated_in: str | None = None
    """For a deprecated rule, the release that deprecated it. For an obsolete
    rule, the same, if known."""
    obsolete_in: str | None = None
    """For an obsolete rule, the release that made it obsolete. For a
    deprecated rule, the release planned to make it obsolete, if known."""

    @property
    def severity(self) -> Severity:
        """The severity, given by the first letter of the code."""
        return SEVERITIES[self.code[0]]

    @property
    def releases(self) -> str:
        """The known releases of a retired rule, such as ``deprecated since 1.3``."""
        releases: list[str] = []
        if self.deprecated_in is not None:
            releases.append(f"deprecated since {self.deprecated_in}")
        if self.obsolete_in is not None:
            when = "since" if self.status is Status.OBSOLETE else "in"
            releases.append(f"obsolete {when} {self.obsolete_in}")
        return ", ".join(releases)

    @property
    def lifecycle(self) -> str | None:
        """Describe the status of a deprecated or obsolete rule."""
        new = self.replaced_by
        match self.status:
            case Status.ACTIVE:
                return None
            case Status.DEPRECATED:
                fate = f"replaced by {new}" if new else "removed"
                return f"to be {fate}: {self.releases}"
            case Status.OBSOLETE:
                return f"replaced by {new}: {self.releases}" if new else self.releases
            case _:
                assert_never(self.status)


@dataclass(frozen=True, slots=True)
class Context:
    """What a check knows besides the node it reads."""

    dialect: Dialect
    """The cron implementation."""
    system: bool
    """The crontab is a system crontab, whose jobs have a user field."""


CheckFunction = Callable[[CheckNodeT, Context], Iterator[Diagnostic]]
ParseFunction = Callable[[ParseNodeT], Iterator[Diagnostic]]


@dataclass(frozen=True, slots=True)
class ReadingRule(Rule):
    """A rule with functions that read some kinds of nodes."""

    # Not compared: functions are added after the rule is created.
    readers: dict[type, Callable[..., Iterator[Diagnostic]]] = field(
        default_factory=dict[type, Callable[..., Iterator[Diagnostic]]], compare=False, kw_only=True
    )
    """The function reading each kind of node, including its subclasses."""


@dataclass(frozen=True, slots=True)
class Check(ReadingRule):
    """A rule that reads the nodes of the parsed crontab."""

    def reads(
        self, node_type: type[CheckNodeT]
    ) -> Callable[[CheckFunction[CheckNodeT]], CheckFunction[CheckNodeT]]:
        """Return a decorator adding the function that reads a kind of node."""

        def add(function: CheckFunction[CheckNodeT]) -> CheckFunction[CheckNodeT]:
            self.readers[node_type] = function
            return function

        return add


@dataclass(frozen=True, slots=True)
class ParseRule(ReadingRule):
    """A rule that reads what a parser is about to read."""

    def reads(
        self, node_type: type[ParseNodeT]
    ) -> Callable[[ParseFunction[ParseNodeT]], ParseFunction[ParseNodeT]]:
        """Return a decorator adding the function that reads a kind of node."""

        def add(function: ParseFunction[ParseNodeT]) -> ParseFunction[ParseNodeT]:
            self.readers[node_type] = function
            return function

        return add
