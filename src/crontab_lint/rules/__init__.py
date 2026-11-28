"""Registry of the lint rules.

Codes are ``<severity letter><class digit><two digits>``. The severity letter
is ``E`` (error), ``W`` (warning), ``N`` (note: behavior depending on how cron
was built or configured, to check by hand) or ``S`` (style: valid and working,
but could be written more simply). The classes follow the order in which
things appear in a crontab:

- ``1``: file and line structure
- ``2``: environment variables
- ``3``: schedule (time fields and ``@`` specials)
- ``4``: user field (system crontabs)
- ``5``: command
- ``9``: linter directives

Each rule is in the subpackage of its class, in a module named after its code,
such as ``schedule/w301.py``. The module registers its rule, with all about
it: the code, the summary, the status, and the functions that find it. The
kind of rule tells who calls them:

- A ``Check`` reads the parsed crontab: ``walk()`` calls ``run_checks()`` on
  each node.
- A ``ParseRule`` reads what a parser is about to read: the parser calls
  ``check_syntax()`` on it, and an error stops it.

An obsolete rule is a plain ``Rule``: nothing reports it.
"""

from crontab_lint.rules.catalog import RULES, register
from crontab_lint.rules.rule import (
    CLASSES,
    SEVERITIES,
    Check,
    CheckNode,
    Context,
    ParseNode,
    ParseRule,
    Rule,
    Status,
)
from crontab_lint.rules.run import check_syntax, has_error, run_checks

__all__ = [
    "CLASSES",
    "RULES",
    "SEVERITIES",
    "Check",
    "CheckNode",
    "Context",
    "ParseNode",
    "ParseRule",
    "Rule",
    "Status",
    "check_syntax",
    "has_error",
    "register",
    "run_checks",
]
