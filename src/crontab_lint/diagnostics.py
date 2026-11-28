"""Diagnostics reported by the linter."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # The rules import this module.
    from crontab_lint.rules import Rule


class Severity(StrEnum):
    """How serious an issue is, given by the first letter of its rule code."""

    ERROR = "error"
    """Cron rejects the line."""
    WARNING = "warning"
    """Cron accepts it, but it is risky or does not do what it seems to."""
    NOTE = "note"
    """The behavior depends on how cron was built: check it by hand."""
    STYLE = "style"
    """Valid and working, but it could be written more simply."""


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A single problem found in a crontab."""

    rule: "Rule"
    """The rule that the problem breaks."""
    line: int
    """1-based line number."""
    column: int
    """1-based column number."""
    message: str
    """Human-readable description."""

    @property
    def code(self) -> str:
        """The code of the rule, e.g. ``E201``."""
        return self.rule.code

    @property
    def severity(self) -> Severity:
        """How serious the problem is."""
        return self.rule.severity

    def format(self, source: str) -> str:
        """Format the diagnostic as ``source:line:col: CODE: message``."""
        return f"{source}:{self.line}:{self.column}: {self.code}: {self.message}"
