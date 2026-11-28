"""Linting of a crontab: parse it, run the checks, apply the directives."""

from dataclasses import dataclass, replace

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import DEFAULT_DIALECT, DIALECTS, Dialect
from crontab_lint.directives import Directives, Operation, parse_directives
from crontab_lint.rules import RULES, Context, Status, run_checks
from crontab_lint.syntax import Crontab, Entry, Job, Statement, parse_crontab


@dataclass(frozen=True, slots=True)
class Settings:
    """Settings of the linter at one level, such as the command line.

    The command line and the configuration file can set them all, while the
    ``# crontab-lint:`` directives of a crontab only set some of them (see
    ``directives.py``)::

        Setting   Command line           Configuration file   Directive
        dialect   --dialect              dialect              dialect=
        rules     --disable, --enable    disable, enable      disable=, enable=,
                                                              disable-next-line=
        system    --system               system               -
        verbose   --verbose              verbose              -
    """

    dialect: Dialect | None = None
    """The cron implementation, or ``None`` if not set at this level."""
    system: bool | None = None
    """Whether the crontab is a system crontab (``/etc/crontab``,
    ``/etc/cron.d/*``), whose entries have a user field, or ``None`` if not
    set at this level."""
    rules: tuple[Operation, ...] = ()
    """Rules to disable or enable. When several match a code, the last one
    wins."""
    verbose: bool | None = None
    """Whether the command line prints more information, such as the
    configuration file used, or ``None`` if not set at this level. ``lint()``
    ignores it."""


_UNSET = Settings()


def lint(
    text: str, *, overrides: Settings = _UNSET, defaults: Settings = _UNSET
) -> list[Diagnostic]:
    """Lint the content of a crontab.

    The settings come from three levels, the first one setting a value wins:
    ``overrides``, then the ``# crontab-lint:`` directives in the crontab, then
    ``defaults``. Without any, the dialect is the default one, and the crontab
    is a user crontab.

    Args:
        text: The crontab content.
        overrides: The strongest settings, such as from the command line.
        defaults: The weakest settings, such as from the configuration file.

    Returns:
        The diagnostics, sorted by position.
    """
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    directives = parse_directives(
        [line.removesuffix("\r") for line in lines], overrides.rules, defaults.rules
    )
    dialect = (
        overrides.dialect
        or DIALECTS.get(directives.dialect or "")
        or defaults.dialect
        or DEFAULT_DIALECT
    )
    # The directives cannot set it.
    system = next((s for s in (overrides.system, defaults.system) if s is not None), False)

    crontab = parse_crontab(text, dialect, system=system)
    first_lines = crontab.first_lines
    diagnostics = [
        d
        for d in walk(crontab, Context(dialect, system)) + directives.diagnostics
        if not directives.suppresses(d, first_lines.get(d.line, d.line))
    ]
    diagnostics += _unused_disables(directives)
    diagnostics = [_with_lifecycle(d) for d in diagnostics]
    return sorted(diagnostics, key=lambda d: (d.line, d.column, d.code))


def walk(crontab: Crontab, context: Context) -> list[Diagnostic]:
    """Run the checks on every node of a crontab, with the parse errors.

    Args:
        crontab: The parsed crontab.
        context: What the checks know besides the nodes.

    Returns:
        The diagnostics, unsorted.
    """
    diagnostics = run_checks(crontab, context)
    for entry in crontab.entries:
        found = run_checks(entry, context)
        if isinstance(entry, Statement):
            found += entry.diagnostics
        if isinstance(entry, Job):
            for field in entry.fields:
                found += field.diagnostics
                found += run_checks(field, context)
        if isinstance(entry, Statement):
            found = [_physical(diagnostic, entry) for diagnostic in found]
        diagnostics += found
    return diagnostics


def _physical(diagnostic: Diagnostic, entry: Entry) -> Diagnostic:
    """Move a diagnostic on joined lines to the physical line it is on."""
    if len(entry.segments) == 1 or diagnostic.line != entry.line:
        return diagnostic
    offset = diagnostic.column - 1
    segment = next(s for s in reversed(entry.segments) if s.start <= offset)
    return replace(diagnostic, line=segment.line, column=offset - segment.start + 1)


def _with_lifecycle(diagnostic: Diagnostic) -> Diagnostic:
    """Tell in the message of a deprecated rule what will become of it."""
    rule = RULES[diagnostic.code]
    if rule.status is not Status.DEPRECATED:
        return diagnostic
    message = f"{diagnostic.message} ({rule.lifecycle})"
    return replace(diagnostic, message=message)


def _unused_disables(directives: Directives) -> list[Diagnostic]:
    unused = directives.unused_disables()
    kept = [(op, d) for op, d in unused if not directives.suppresses(d)]
    # Some of the unused ones may just have been used to suppress others.
    return [d for op, d in kept if op not in directives.used]
