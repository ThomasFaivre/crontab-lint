"""W103: comment ending with a backslash: the next line joins the comment."""

import itertools
from collections.abc import Iterator

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.rules import Check, Context, register
from crontab_lint.syntax import Comment

W103 = register(Check("W103", "comment ending with a backslash: the next line joins the comment"))


@W103.reads(Comment)
def _check(comment: Comment, context: Context) -> Iterator[Diagnostic]:
    for previous, segment in itertools.pairwise(comment.segments):
        if segment.text.strip(" \t"):
            # Reported on the backslash that joins the first non-blank line.
            yield Diagnostic(
                W103,
                previous.line,
                len(previous.text) + 1,
                f"{context.dialect.name} joins the next line to a comment ending with a "
                f"backslash: line {segment.line} is ignored",
            )
            return
