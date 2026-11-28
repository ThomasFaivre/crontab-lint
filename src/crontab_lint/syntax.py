"""The crontab model, and its parser.

The parser reads a crontab as the dialect does: it joins the continued lines,
cuts what the dialect takes as a comment, and turns each line into an entry.
At each part of an entry, it asks the parse rules whether the dialect can
read it: a job with fewer than 5 time fields is an error. The other rules are
checks, which read the entries.
"""

import re
from dataclasses import dataclass

from crontab_lint.diagnostics import Diagnostic
from crontab_lint.dialects import Dialect
from crontab_lint.fields import TIME_FIELDS, Field, parse_field
from crontab_lint.rules import CheckNode, ParseNode, check_syntax, has_error

ENV_RE = re.compile(
    r"[ \t]*(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P<before>[ \t]*)="
    r"(?P<after>[ \t]*)(?P<value>.*)"
)
TOKEN_RE = re.compile(r"[^ \t]+")
JOB_START_RE = re.compile(r"-?[0-9*@~]")


@dataclass(frozen=True, slots=True)
class Segment:
    """Part of a logical line coming from a physical line."""

    start: int
    """0-based offset of the part in the logical line."""
    line: int
    """The physical line."""
    text: str
    """The part, without the line terminator nor the continuation backslash."""


@dataclass(frozen=True, slots=True)
class Token:
    """A word of a job."""

    text: str
    """The word as written."""
    start: int
    """0-based offset in the line."""


@dataclass(frozen=True, slots=True)
class Entry(CheckNode):
    """A logical line: a physical line, or the lines a backslash joins."""

    line: int
    """The first physical line."""
    segments: tuple[Segment, ...]
    """The physical lines it comes from."""
    text: str
    """The logical line, without the carriage return ending it."""
    carriage_return: tuple[int, int] | None
    """Line and column of the carriage return ending it, if any. ``None`` for
    a statement cut at a comment, as the comment holds it."""


@dataclass(frozen=True, slots=True)
class Comment(Entry):
    """A comment line."""


@dataclass(frozen=True, slots=True)
class Blank(Entry):
    """A line holding only blanks."""


@dataclass(frozen=True, slots=True)
class Statement(Entry):
    """A line that cron reads as an entry: an assignment, a job or neither."""

    cut: int | None
    """Offset at which the dialect cuts the line at a ``#``, if any."""
    diagnostics: tuple[Diagnostic, ...]
    """What the parse rules find in the entry, such as what prevents reading
    it."""

    @property
    def content(self) -> str:
        """The line that cron reads, cut at a comment if the dialect does."""
        return self.text if self.cut is None else self.text[: self.cut]


@dataclass(frozen=True, slots=True)
class Invalid(Statement):
    """A line that is neither an assignment nor a job."""


@dataclass(frozen=True, slots=True)
class Assignment(Statement):
    """An environment assignment, ``NAME=value``."""

    name: str
    """The name of the variable."""
    name_column: int
    """1-based column of the name."""
    spaces: bool
    """Blanks are around ``=``."""
    honored: bool
    """The dialect reads assignments, and honors this variable."""
    value: str | None
    """The value that cron sets, or ``None`` if cron ignores the assignment."""
    written_column: int
    """1-based column of the value as written."""
    value_column: int
    """1-based column of the value that cron sets, after its quotes."""
    first_word: str | None
    """The first word of the value, if the dialect only keeps it from a value
    holding several words."""


@dataclass(frozen=True, slots=True)
class Job(Statement):
    """A job: a schedule, a user in system crontabs, and a command."""

    special: Token | None
    """The ``@`` schedule, if any."""
    fields: tuple[Field, ...]
    """The 5 time fields, or none for an ``@`` schedule or missing fields."""
    user: Token | None
    """The user field of a system crontab."""
    command: Token | None
    """The first word of the command, if any."""
    complete: bool
    """The parser read the job up to its command. Otherwise, an error is in
    ``diagnostics``."""


@dataclass(frozen=True, slots=True)
class Crontab(CheckNode):
    """A crontab, as the dialect reads it."""

    lines: tuple[str, ...]
    """The physical lines, without the newlines."""
    missing_newline: bool
    """The last line has no newline."""
    entries: tuple[Entry, ...]
    """The logical lines, in order."""

    @property
    def first_lines(self) -> dict[int, int]:
        """For each physical line joined to a previous one, the first line."""
        return {
            segment.line: entry.line for entry in self.entries for segment in entry.segments[1:]
        }


@dataclass(frozen=True, slots=True)
class UnknownLine(ParseNode):
    """A line that is neither a comment, a job nor an assignment."""

    line: int
    """The first physical line."""
    column: int
    """1-based column of the first character that is not a blank."""


@dataclass(frozen=True, slots=True)
class PrefixSyntax(ParseNode):
    """The ``-`` before the schedule of a job, which disables its logging."""

    dialect: Dialect
    """The cron implementation."""
    token: Token
    """The first word of the job, starting with the prefix."""
    line: int
    """Line of the job."""


@dataclass(frozen=True, slots=True)
class ScheduleSyntax(ParseNode):
    """The words of a job, starting with the time fields."""

    words: tuple[Token, ...]
    """The words, without the ``-`` prefix."""
    line: int
    """Line of the job."""


@dataclass(frozen=True, slots=True)
class UserSyntax(ParseNode):
    """The words of a system crontab job after the schedule, starting with the user."""

    words: tuple[Token, ...]
    """The words, from the user field to the end of the job."""
    line: int
    """Line of the job."""
    end: int
    """1-based column of the end of the job."""


def parse_crontab(text: str, dialect: Dialect, *, system: bool) -> Crontab:
    """Parse a crontab as the dialect reads it.

    Args:
        text: The content of the crontab.
        dialect: The cron implementation.
        system: The crontab is a system crontab, whose jobs have a user field.

    Returns:
        The crontab, with its entries.
    """
    lines = text.split("\n")
    missing_newline = lines[-1] != ""
    if not missing_newline:
        lines.pop()
    entries: list[Entry] = []
    index = 0
    while index < len(lines):
        first = index + 1
        joined, continued, carriage_return = _physical_line(first, lines[index], dialect)
        segments = [Segment(0, first, joined)]
        while continued and index + 1 < len(lines):
            index += 1
            part, continued, carriage_return = _physical_line(index + 1, lines[index], dialect)
            segments.append(Segment(len(joined), index + 1, part))
            joined += part
        logical = _Logical(first, tuple(segments), joined, carriage_return)
        entries.append(_entry(logical, dialect, system=system))
        index += 1
    return Crontab(tuple(lines), missing_newline, tuple(entries))


@dataclass(frozen=True, slots=True)
class _Logical:
    """What the entries of a logical line share."""

    line: int
    """The first physical line."""
    segments: tuple[Segment, ...]
    """The physical lines it comes from."""
    text: str
    """The logical line, without the line terminators."""
    carriage_return: tuple[int, int] | None
    """Line and column of the carriage return ending it, if any."""


def _physical_line(
    lineno: int, line: str, dialect: Dialect
) -> tuple[str, bool, tuple[int, int] | None]:
    """Return the line without its terminator, if it continues, and its carriage return."""
    if line.endswith("\r"):
        # The CR is what ends the line, not the backslash before it.
        return line.removesuffix("\r"), False, (lineno, len(line))
    if dialect.line_continuation and line.endswith("\\"):
        return line.removesuffix("\\"), True, None
    return line, False, None


def _entry(logical: _Logical, dialect: Dialect, *, system: bool) -> Entry:
    line, segments, text = logical.line, logical.segments, logical.text
    stripped = text.lstrip(" \t")
    if stripped.startswith("#"):
        return Comment(line, segments, text, logical.carriage_return)
    if not stripped:
        return Blank(line, segments, text, logical.carriage_return)
    index = text.find("#") if dialect.hash_ends_line else -1
    cut = None if index == -1 else index
    # The comment holds the carriage return of a cut line.
    carriage_return = logical.carriage_return if cut is None else None
    content = text if cut is None else text[:cut]
    if JOB_START_RE.match(stripped):
        job = _read_job(content, line, dialect, system=system)
        return Job(
            line,
            segments,
            text,
            carriage_return,
            cut,
            job.diagnostics,
            job.special,
            job.fields,
            job.user,
            job.command,
            job.complete,
        )
    match = ENV_RE.fullmatch(content)
    if match is None:
        found = check_syntax(UnknownLine(line, len(text) - len(stripped) + 1))
        return Invalid(line, segments, text, carriage_return, cut, tuple(found))
    name = match["name"]
    honored = dialect.environment and (dialect.variables is None or name in dialect.variables)
    spaces = bool(match["before"] or match["after"])
    value = _read_value(match, dialect) if honored and (dialect.env_spaces or not spaces) else None
    written_column = match.start("value") + 1
    value_column = (
        written_column + 1 if value is not None and value.quotes_stripped else written_column
    )
    return Assignment(
        line,
        segments,
        text,
        carriage_return,
        cut,
        (),
        name=name,
        name_column=match.start("name") + 1,
        spaces=spaces,
        honored=honored,
        value=None if value is None else value.text,
        written_column=written_column,
        value_column=value_column,
        first_word=None if value is None else value.first_word,
    )


@dataclass(frozen=True, slots=True)
class _Value:
    """The value of an assignment, as cron reads it."""

    text: str
    """The value that cron sets."""
    first_word: str | None
    """The first word, if the dialect only keeps it."""
    quotes_stripped: bool
    """The dialect strips the quotes around the value."""


def _read_value(match: re.Match[str], dialect: Dialect) -> _Value:
    value = match["value"].rstrip(" \t")
    first_word = None
    if not dialect.env_spaces:
        word = value.split(maxsplit=1)[0] if value else ""
        if word != value:
            first_word = value = word
    stripped = (
        dialect.env_strips_quotes
        and value[:1] in ("'", '"')
        and len(value) > 1
        and value[-1] == value[0]
    )
    if stripped:
        value = value[1:-1]
    return _Value(value, first_word, stripped)


@dataclass(frozen=True, slots=True)
class _JobParts:
    diagnostics: tuple[Diagnostic, ...]
    """What the parse rules find in the job, such as what prevents reading
    it."""
    special: Token | None = None
    """The ``@`` schedule, if any."""
    fields: tuple[Field, ...] = ()
    """The 5 time fields, if the parser read them."""
    user: Token | None = None
    """The user field, if the parser read it."""
    command: Token | None = None
    """The first word of the command, if any."""
    complete: bool = False
    """The parser read the job up to its command."""


def _read_job(content: str, line: int, dialect: Dialect, *, system: bool) -> _JobParts:
    diagnostics: list[Diagnostic] = []

    def readable(node: ParseNode) -> bool:
        found = check_syntax(node)
        diagnostics.extend(found)
        return not has_error(found)

    tokens = [Token(m[0], m.start()) for m in TOKEN_RE.finditer(content)]
    first = tokens[0]
    if first.text.startswith("-"):
        # The rest of the job is read even if the dialect cannot read it.
        readable(PrefixSyntax(dialect, first, line))
        tokens[0] = Token(first.text[1:], first.start + 1)

    special = None
    fields: tuple[Field, ...] = ()
    if tokens[0].text.startswith("@"):
        special, rest = tokens[0], tokens[1:]
    else:
        if not readable(ScheduleSyntax(tuple(tokens), line)):
            return _JobParts(tuple(diagnostics))
        fields = tuple(
            parse_field(token.text, spec, dialect, line=line, start=token.start)
            for token, spec in zip(tokens, TIME_FIELDS, strict=False)
        )
        rest = tokens[len(TIME_FIELDS) :]

    user = None
    if system:
        if not readable(UserSyntax(tuple(rest), line, len(content) + 1)):
            return _JobParts(tuple(diagnostics), special, fields)
        user, rest = rest[0], rest[1:]
    if rest and dialect.command_options and rest[0].text == "-n":
        rest = rest[1:]
    command = rest[0] if rest else None
    return _JobParts(tuple(diagnostics), special, fields, user, command, complete=True)
