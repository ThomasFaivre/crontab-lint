"""The catalog of the rules, which register themselves from their modules."""

import importlib
import pkgutil
from collections.abc import Iterator, MutableMapping
from pathlib import Path
from typing import TypeVar

from crontab_lint.rules.rule import Rule

RuleT = TypeVar("RuleT", bound=Rule)

_REGISTERED: dict[str, Rule] = {}


def register(rule: RuleT) -> RuleT:
    """Add a rule to the catalog, from its module.

    Args:
        rule: The rule.

    Returns:
        The rule, to add the functions that report it.

    Raises:
        ValueError: If another rule has the same code.
    """
    if rule.code in _REGISTERED:
        raise ValueError(f"{rule.code} is registered twice")
    _REGISTERED[rule.code] = rule
    return rule


def _order(rule: Rule) -> tuple[str, int, str]:
    """Sort the rules by class, then by severity, then by number."""
    return rule.code[1], "EWNS".index(rule.code[0]), rule.code[2:]


class _Catalog(MutableMapping[str, Rule]):
    """The rules by code.

    It imports the rule modules, which register their rules, on first use
    rather than on import: the rules import the parsers, which import the
    rules package.
    """

    def __init__(self) -> None:
        self._rules: dict[str, Rule] | None = None

    @property
    def _loaded(self) -> dict[str, Rule]:
        if self._rules is None:
            for module in pkgutil.walk_packages([str(Path(__file__).parent)], f"{__package__}."):
                importlib.import_module(module.name)
            rules = sorted(_REGISTERED.values(), key=_order)
            self._rules = {rule.code: rule for rule in rules}
        return self._rules

    def __getitem__(self, code: str) -> Rule:
        return self._loaded[code]

    def __setitem__(self, code: str, rule: Rule) -> None:
        self._loaded[code] = rule

    def __delitem__(self, code: str) -> None:
        del self._loaded[code]

    def __iter__(self) -> Iterator[str]:
        return iter(self._loaded)

    def __len__(self) -> int:
        return len(self._loaded)


RULES: MutableMapping[str, Rule] = _Catalog()
"""The rules by code, in the order of their classes and severities."""
