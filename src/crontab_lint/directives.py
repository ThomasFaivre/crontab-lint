"""In-file ``# crontab-lint:`` directives.

A directive is a comment line such as::

    # crontab-lint: dialect=NAME
    # crontab-lint: disable=W201,E3 enable=E304
    # crontab-lint: disable-next-line=W501

- ``dialect=NAME`` sets the dialect for the whole file, unless the caller
  (e.g. ``--dialect``) forces one.
- ``disable=CODES`` disables rules from the next line to the end of the file,
  or until ``enable=CODES``.
- ``disable-next-line=CODES`` disables rules for the next line only.

CODES is a comma-separated list of rule codes or code prefixes (``W2``, ``E``).
A word starting with ``#`` starts a note, which is ignored up to the end of
the line.
When several ``disable`` and ``enable`` match a code, the last one wins, so
``disable=E3 enable=E304`` disables all schedule errors but E304.

The caller's overrides (``--disable``/``--enable``) override the directives,
which override the caller's defaults (the configuration file). A ``disable``
directive that suppresses nothing is reported.
"""

import itertools
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.rules import RULES, ParseNode, check_syntax, has_error

PREFIX = "crontab-lint:"
KEYS = ("dialect", "disable", "enable", "disable-next-line")

_DIRECTIVE_RE = re.compile(rf"[ \t]*#[ \t]*{re.escape(PREFIX)}")
_ITEM_RE = re.compile(r"[^ \t]+")


@dataclass(frozen=True, slots=True)
class Selector(ParseNode):
    """A rule code or prefix, in a directive, on the command line or in the configuration."""

    text: str
    """The rule code or prefix as written."""
    line: int
    """Line of the directive, or 0 if not from the crontab."""
    column: int
    """1-based column of the selector, or 0 if not from the crontab."""


@dataclass(frozen=True, slots=True)
class DirectiveSyntax(ParseNode):
    """A directive, with its items: ``key=value`` words."""

    items: tuple[str, ...]
    """The items, up to a note."""
    line: int
    """Line of the directive."""
    column: int
    """1-based column after the prefix."""


@dataclass(frozen=True, slots=True)
class ItemSyntax(ParseNode):
    """An item of a directive."""

    key: str
    """The key, before ``=``."""
    value: str
    """The value after ``=``, empty without one."""
    line: int
    """Line of the directive."""
    column: int
    """1-based column of the item."""


@dataclass(frozen=True, slots=True)
class DialectSyntax(ParseNode):
    """The value of a ``dialect=`` item."""

    name: str
    """The dialect name as written."""
    current: str | None
    """The dialect that a previous directive sets, if any."""
    current_line: int
    """Line of the previous directive, or 0 without one."""
    line: int
    """Line of the directive."""
    column: int
    """1-based column of the name."""


@dataclass(frozen=True, slots=True)
class Operation:
    """A ``disable`` or ``enable`` of a selector."""

    selector: str
    """A rule code or prefix."""
    disable: bool
    """Whether this disables or enables the rules."""
    line: int = 0
    """Line of the directive, or 0 if not from the crontab."""
    column: int = 0
    """Column of the selector in the directive."""
    # Not compared: the selector already differs from the written one.
    implied: bool = field(default=False, compare=False)
    """Whether it applies to the replacement of the deprecated rule that the
    selector names, rather than to the selector itself."""


Operations = tuple[Operation, ...]


@dataclass(frozen=True, slots=True)
class UnusedDisable(ParseNode):
    """A ``disable`` operation of a directive that suppresses nothing."""

    operation: Operation
    """The operation."""


def parse_selector(
    selector: str, *, disable: bool, line: int = 0, column: int = 0
) -> tuple[Operations, Diagnostic | None]:
    """Parse a selector of a directive, of the command line or of the configuration.

    Args:
        selector: A rule code or prefix.
        disable: Whether the operations disable or enable the rules.
        line: Line of the directive, or 0 if not from the crontab.
        column: Column of the selector in the directive.

    Returns:
        The operations, none if the selector is invalid, and the diagnostic
        about the selector, if any: an error, or a warning.
    """
    diagnostics = check_syntax(Selector(selector, line, column))
    errors = [d for d in diagnostics if d.severity is Severity.ERROR]
    if errors:
        return (), errors[0]
    operation = Operation(selector, disable, line, column)
    if not diagnostics:
        return (operation,), None
    replacement = RULES[selector].replaced_by
    if replacement is None:
        return (operation,), diagnostics[0]
    # The replacement reports the same problems: disabling one must not show
    # the other.
    implied = Operation(replacement, disable, line, column, implied=True)
    return (operation, implied), diagnostics[0]


def deciding_operation(code: str, operations: Operations) -> Operation | None:
    """Return the last operation matching ``code``, which decides its state."""
    decision = None
    for operation in operations:
        if code.startswith(operation.selector):
            decision = operation
    return decision


@dataclass(slots=True)
class Directives:
    """Directives found in a crontab."""

    dialect: str | None = None
    """The dialect set by ``dialect=``, if any."""
    overrides: Operations = ()
    """The caller's operations, which apply to all lines and override the
    directives."""
    defaults: Operations = ()
    """The caller's operations, which apply to all lines where no directive
    nor override decides."""
    operations: dict[int, Operations] = field(default_factory=dict[int, Operations])
    """For each line number, the directive operations in effect."""
    disables: list[Operation] = field(default_factory=list[Operation])
    """The ``disable`` operations of the directives."""
    used: set[Operation] = field(default_factory=set[Operation])
    """The directive operations that suppress a diagnostic, even if
    overridden."""
    diagnostics: list[Diagnostic] = field(default_factory=list[Diagnostic])
    """Problems in the directives themselves."""

    def suppresses(self, diagnostic: Diagnostic, line: int | None = None) -> bool:
        """Tell whether ``diagnostic`` is disabled, recording what disabled it.

        Args:
            diagnostic: The diagnostic to check.
            line: Line whose directives apply, if not the line of the
                diagnostic: the first line of joined lines.

        Returns:
            Whether a ``disable`` operation decides for the code of
            ``diagnostic``.
        """
        code = diagnostic.code
        if line is None:
            line = diagnostic.line
        directive = deciding_operation(code, self.operations.get(line, ()))
        if directive is not None and directive.disable:
            # Used even if overridden: the directive is not useless.
            self.used.add(directive)
        operation = (
            deciding_operation(code, self.overrides)
            or directive
            or deciding_operation(code, self.defaults)
        )
        return operation is not None and operation.disable

    def unused_disables(self) -> list[tuple[Operation, Diagnostic]]:
        """Return the ``disable`` operations not used so far, with their warnings."""
        return [
            (operation, warning)
            for operation in self.disables
            if operation not in self.used
            for warning in check_syntax(UnusedDisable(operation))
        ]


def parse_directives(
    lines: Sequence[str],
    overrides: Sequence[Operation] = (),
    defaults: Sequence[Operation] = (),
) -> Directives:
    """Parse the directives of a crontab.

    Args:
        lines: The crontab lines, without line terminators.
        overrides: Operations overriding the directives on all lines, e.g.
            from the command line.
        defaults: Operations applying where no directive nor override
            decides, e.g. from the configuration file.

    Returns:
        The directives, with the diagnostics about them.
    """
    parser = _DirectiveParser(tuple(overrides), tuple(defaults))
    for lineno, line in enumerate(lines, 1):
        parser.parse_line(lineno, line)
    return parser.result


class _DirectiveParser:
    def __init__(self, overrides: Operations, defaults: Operations) -> None:
        self.result = Directives(overrides=overrides, defaults=defaults)
        self.operations: Operations = ()
        self.next_line: Operations = ()
        self.dialect_line = 0

    def readable(self, node: ParseNode) -> bool:
        found = check_syntax(node)
        self.result.diagnostics += found
        return not has_error(found)

    def parse_line(self, lineno: int, line: str) -> None:
        # Directives take effect on the line after them.
        if self.operations or self.next_line:
            self.result.operations[lineno] = self.operations + self.next_line
        self.next_line = ()

        match = _DIRECTIVE_RE.match(line)
        if match is None:
            return
        items = list(
            itertools.takewhile(
                lambda item: not item[0].startswith("#"),
                _ITEM_RE.finditer(line, match.end()),
            )
        )
        words = tuple(item[0] for item in items)
        if not self.readable(DirectiveSyntax(words, lineno, match.end() + 1)):
            return
        for item in items:
            self.parse_item(lineno, item.start() + 1, item[0])

    def parse_item(self, lineno: int, column: int, item: str) -> None:
        key, _, value = item.partition("=")
        if not self.readable(ItemSyntax(key, value, lineno, column)):
            return

        column += len(key) + 1
        if key == "dialect":
            self.set_dialect(lineno, column, value)
            return

        operations: Operations = ()
        for selector in value.split(","):
            parsed, diagnostic = parse_selector(
                selector, disable=key != "enable", line=lineno, column=column
            )
            column += len(selector) + 1
            if diagnostic is not None:
                self.result.diagnostics.append(diagnostic)
            operations += parsed
        # An implied operation may well suppress nothing yet.
        self.result.disables += [op for op in operations if op.disable and not op.implied]
        if key == "disable-next-line":
            self.next_line += operations
        else:
            self.operations += operations

    def set_dialect(self, lineno: int, column: int, dialect: str) -> None:
        current = self.result.dialect
        node = DialectSyntax(dialect, current, self.dialect_line, lineno, column)
        if self.readable(node):
            self.result.dialect = dialect
            self.dialect_line = lineno
