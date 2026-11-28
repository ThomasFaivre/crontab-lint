"""What the parsers and the linter call to run the rules on a node."""

from collections.abc import Callable, Iterable, Iterator
from functools import cache

from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.rules.catalog import RULES
from crontab_lint.rules.rule import (
    Check,
    CheckNode,
    Context,
    ParseNode,
    ParseRule,
    ReadingRule,
)


@cache
def _readers(
    kind: type[ReadingRule], node_type: type[CheckNode | ParseNode]
) -> tuple[Callable[..., Iterator[Diagnostic]], ...]:
    """Return the functions of the rules of a kind that read a kind of node."""
    return tuple(
        function
        for rule in RULES.values()
        if isinstance(rule, kind)
        for read_type, function in rule.readers.items()
        if issubclass(node_type, read_type)
    )


def run_checks(node: CheckNode, context: Context) -> list[Diagnostic]:
    """Run on a node of the parsed crontab the checks reading it.

    Args:
        node: The crontab, an entry or a time field.
        context: What the checks know besides the node.

    Returns:
        The diagnostics.
    """
    return [
        diagnostic
        for function in _readers(Check, type(node))
        for diagnostic in function(node, context)
    ]


def check_syntax(node: ParseNode) -> list[Diagnostic]:
    """Run on a node that a parser is about to read the parse rules reading it.

    Args:
        node: What the parser is about to read.

    Returns:
        The diagnostics. With an error, the parser cannot read the node.
    """
    return [
        diagnostic for function in _readers(ParseRule, type(node)) for diagnostic in function(node)
    ]


def has_error(diagnostics: Iterable[Diagnostic]) -> bool:
    """Tell whether some diagnostics are errors."""
    return any(diagnostic.severity is Severity.ERROR for diagnostic in diagnostics)
