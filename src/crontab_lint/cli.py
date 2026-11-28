"""Command-line interface."""

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import BinaryIO

from crontab_lint import __version__
from crontab_lint.config import ConfigError, load_config
from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.dialects import DEFAULT_DIALECT, DIALECTS
from crontab_lint.directives import Directives, Operation, parse_selector
from crontab_lint.linter import Settings, lint
from crontab_lint.rules import CLASSES, RULES

EXIT_OK = 0
EXIT_ISSUES = 1
EXIT_USAGE = 2

STDIN_NAME = "<stdin>"
COMMAND_LINE_NAME = "<command line>"


def build_parser() -> argparse.ArgumentParser:
    """Return the parser of the command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="crontab-lint",
        description="Lint crontab files.",
        epilog=(
            f"exit status: {EXIT_OK} if no issues, {EXIT_ISSUES} if any was found "
            f"(error, warning, note or style), {EXIT_USAGE} on usage or I/O errors"
        ),
    )
    parser.add_argument("-V", "--version", action="version", version=__version__)
    parser.add_argument(
        "--dialect",
        choices=DIALECTS,
        help="cron implementation, overriding 'dialect=' directives in the "
        "crontabs (default: the directive, else the configuration file, else "
        f"{DEFAULT_DIALECT.name})",
    )
    parser.add_argument(
        "--config",
        type=Path,
        metavar="PATH",
        help="configuration file (default: the first crontab-lint.toml, "
        ".crontab-lint.toml or pyproject.toml with a [tool.crontab-lint] table "
        "in the directory of the files or its parents, up to the project root "
        "holding .git or .hg, else $XDG_CONFIG_HOME/crontab-lint.toml)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action=argparse.BooleanOptionalAction,
        help=(
            "print more information, such as the configuration file used "
            "(default: the configuration file, else no)"
        ),
    )
    # Both append to the same list, in command-line order: the last one wins.
    parser.add_argument(
        "--disable",
        action="append",
        dest="overrides",
        type=_disable,
        default=[],
        metavar="CODES",
        help="comma-separated rule codes or prefixes to disable (e.g. W201,E3), "
        "even where a directive enables them; can be repeated, the last "
        "--disable or --enable matching a code wins",
    )
    parser.add_argument(
        "--enable",
        action="append",
        dest="overrides",
        type=_enable,
        metavar="CODES",
        help="comma-separated rule codes or prefixes to enable (e.g. W201,E3), "
        "even where a directive disables them; can be repeated, the last "
        "--disable or --enable matching a code wins",
    )
    parser.add_argument("--list-rules", action="store_true", help="list the rules and exit")
    parser.add_argument(
        "--system",
        action=argparse.BooleanOptionalAction,
        help="lint as a system crontab (/etc/crontab, /etc/cron.d/*), whose "
        "entries have a user field (default: the configuration file, else no)",
    )
    parser.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="crontab files to lint; reads stdin if none is given or FILE is '-'",
    )
    return parser


def main(argv: Sequence[str] | None = None, stdin: BinaryIO | None = None) -> int:
    """Run the CLI.

    Args:
        argv: Command-line arguments, defaults to ``sys.argv[1:]``.
        stdin: Stream to read ``-`` from, defaults to ``sys.stdin``.

    Returns:
        The process exit code.
    """
    args = build_parser().parse_args(argv)
    if args.list_rules:
        _list_rules()
        return EXIT_OK
    files: list[str] = args.files or ["-"]
    try:
        config = load_config(args.config, files=files)
    except ConfigError as exc:
        print(f"crontab-lint: {exc}", file=sys.stderr)
        return EXIT_USAGE
    overrides = Settings(
        dialect=DIALECTS.get(args.dialect or ""),
        system=args.system,
        rules=tuple(operation for operations, _ in args.overrides for operation in operations),
        verbose=args.verbose,
    )
    verbose = config.settings.verbose if args.verbose is None else args.verbose
    if verbose:
        used = (
            f"configuration from {config.path}"
            if config.path is not None
            else "no configuration file"
        )
        print(f"crontab-lint: using {used}", file=sys.stderr)
    # Only the options can disable their own diagnostics, the command line first.
    options = Directives(overrides=overrides.rules, defaults=config.settings.rules)
    option_diagnostics = [(str(config.path), d) for d in config.diagnostics]
    option_diagnostics += [(COMMAND_LINE_NAME, d) for _, group in args.overrides for d in group]
    option_diagnostics = [(s, d) for s, d in option_diagnostics if not options.suppresses(d)]
    for source, d in option_diagnostics:
        print(d.format(source), file=sys.stderr)

    status = EXIT_ISSUES if option_diagnostics else EXIT_OK
    for file in files:
        # Read bytes so that universal newlines don't hide DOS line endings.
        read: Callable[[], bytes]
        if file == "-":
            name, read = STDIN_NAME, (stdin or sys.stdin.buffer).read
        else:
            name, read = file, Path(file).read_bytes
        try:
            text = read().decode()
        except (OSError, UnicodeDecodeError) as exc:
            reason = exc.strerror if isinstance(exc, OSError) else "not valid UTF-8"
            print(f"crontab-lint: {name}: {reason}", file=sys.stderr)
            status = EXIT_USAGE
            continue
        diagnostics = lint(text, overrides=overrides, defaults=config.settings)
        for diagnostic in diagnostics:
            print(diagnostic.format(name))
        if diagnostics and status == EXIT_OK:
            status = EXIT_ISSUES
    return status


# The operations of an option, and the diagnostics about its rule codes.
_Option = tuple[list[Operation], list[Diagnostic]]


def _operations(value: str, *, disable: bool) -> _Option:
    operations: list[Operation] = []
    diagnostics: list[Diagnostic] = []
    for selector in value.split(","):
        parsed, diagnostic = parse_selector(selector, disable=disable)
        if diagnostic is not None and diagnostic.severity is Severity.ERROR:
            raise argparse.ArgumentTypeError(diagnostic.message)
        if diagnostic is not None:
            diagnostics.append(diagnostic)
        operations += parsed
    return operations, diagnostics


def _disable(value: str) -> _Option:
    return _operations(value, disable=True)


def _enable(value: str) -> _Option:
    return _operations(value, disable=False)


def _list_rules() -> None:
    for code, rule in RULES.items():
        line = f"{code}  {rule.severity:<7}  {CLASSES[code[1]]}: {rule.summary}"
        if rule.lifecycle is not None:
            line += f" ({rule.lifecycle})"
        print(line)
