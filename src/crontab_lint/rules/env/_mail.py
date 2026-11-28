"""What the checks on MAILTO and MAILFROM share."""

from crontab_lint.dialects import Dialect
from crontab_lint.syntax import Assignment, Crontab


def first_mailto(crontab: Crontab) -> Assignment | None:
    """Return the first assignment that sets MAILTO, if any."""
    return next(
        (
            entry
            for entry in crontab.entries
            if isinstance(entry, Assignment) and entry.name == "MAILTO" and entry.value is not None
        ),
        None,
    )


def address_problem(assignment: Assignment, dialect: Dialect) -> tuple[int, str] | None:
    """Tell why cron refuses the mail address of a MAILTO or MAILFROM assignment.

    Args:
        assignment: The assignment.
        dialect: The cron implementation.

    Returns:
        The column of the first character cron refuses and the reason, or
        ``None`` if cron accepts the address or does not check it.
    """
    value = assignment.value
    if assignment.name not in ("MAILTO", "MAILFROM") or value is None:
        return None
    allowed = dialect.mailto_chars
    if allowed is None or (dialect.mailto_expands and "$" in value):
        return None
    for offset, char in enumerate(value):
        if char.isascii() and char.isalnum():
            continue
        if offset == 0:
            return assignment.value_column, "must start with a letter or a digit"
        if char not in allowed:
            return assignment.value_column + offset, f"cannot contain {char!r}"
    return None
