"""W502: '#' inside a word or quotes cuts the line: the rest is ignored."""

from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.fields import TIME_FIELDS
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import JOB_START_RE, TOKEN_RE, Statement

W502 = register(Check("W502", "'#' inside a word or quotes cuts the line: the rest is ignored"))


def _is_shell_comment(text: str, index: int, *, system: bool) -> bool:
    """Tell whether ``#`` at ``index`` looks like a comment.

    That is, a ``#`` starting a word, outside quotes, after the value of an
    assignment or in the command of a job.

    Args:
        text: The line.
        index: The position of the ``#`` in ``text``.
        system: The crontab is a system crontab, whose jobs have a user field.

    Returns:
        Whether the shell takes the ``#`` as the start of a comment.
    """
    before = text[:index]
    if not before or before[-1] not in " \t":
        return False
    words = TOKEN_RE.findall(before)
    if JOB_START_RE.match(words[0]):
        schedule = 1 if words[0].lstrip("-").startswith("@") else len(TIME_FIELDS)
        if len(words) <= schedule + int(system):
            return False  # no command before the '#'
    quote = None
    for char in before:
        if quote is None and char in "'\"":
            quote = char
        elif char == quote:
            quote = None
    return quote is None


@W502.reads(Statement)
def _check(statement: Statement, context: Context) -> Iterator[Diagnostic]:
    cut = statement.cut
    if cut is not None and not _is_shell_comment(statement.text, cut, system=context.system):
        yield Diagnostic(
            W502,
            statement.line,
            cut + 1,
            f"{context.dialect.name} cuts the line at the first '#', even inside a word or "
            "quotes: the rest is ignored",
        )
