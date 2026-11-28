"""Command-line interface."""

import argparse
from collections.abc import Sequence

from crontab_lint import __version__

EXIT_OK = 0


def build_parser() -> argparse.ArgumentParser:
    """Return the parser of the command-line arguments."""
    parser = argparse.ArgumentParser(prog="crontab-lint", description="Lint crontab files.")
    parser.add_argument("-V", "--version", action="version", version=__version__)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI.

    Args:
        argv: Command-line arguments, defaults to ``sys.argv[1:]``.

    Returns:
        The process exit code.
    """
    build_parser().parse_args(argv)
    return EXIT_OK
