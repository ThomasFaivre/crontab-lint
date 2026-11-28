"""The configuration file.

The settings are read from the first of these files found in the directory of
the crontabs or one of its parents: ``crontab-lint.toml``,
``.crontab-lint.toml``, or the ``[tool.crontab-lint]`` table of
``pyproject.toml``. The search stops at the root of a project, a directory
holding ``.git`` or ``.hg``. Without any, the user configuration file
``$XDG_CONFIG_HOME/crontab-lint.toml`` is read, if it exists.
:download:`config/crontab-lint.example.toml </../config/crontab-lint.example.toml>`
shows all the settings, with their default values.

They are project defaults: the directives in a crontab override them, and the
command line overrides both.
"""

import datetime
import os
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeGuard

from crontab_lint.diagnostics import Diagnostic, Severity
from crontab_lint.dialects import DIALECTS
from crontab_lint.directives import Operation, parse_selector
from crontab_lint.linter import Settings

# Searched in this order in each directory, from the crontabs' one up.
FILE_NAMES = ("crontab-lint.toml", ".crontab-lint.toml", "pyproject.toml")
# Mark the root of a project, where the search stops. A .git file is found in
# git worktrees and submodules.
_PROJECT_ROOTS = (".git", ".hg")

# The keys of a configuration file, as in crontab-lint.schema.json.
KEYS = ("dialect", "system", "verbose", "disable", "enable")


TomlValue = (
    str
    | int
    | float
    | bool
    | datetime.datetime
    | datetime.date
    | datetime.time
    | list["TomlValue"]
    | dict[str, "TomlValue"]
)
"""A value that ``tomllib`` reads."""


class ConfigError(Exception):
    """A configuration file that cannot be read or is invalid."""


@dataclass(frozen=True, slots=True)
class Config:
    """A configuration file."""

    path: Path | None = None
    """The file, or ``None`` if none was found."""
    settings: Settings = field(default_factory=Settings)
    """Its settings. The rules list the ``disable`` then the ``enable``
    operations, so that ``enable`` wins."""
    diagnostics: tuple[Diagnostic, ...] = ()
    """The diagnostics about the rule codes it names."""


def search_start(files: Sequence[str]) -> Path:
    """Return the directory where the search for a configuration file starts.

    Args:
        files: The crontabs to lint, ``-`` being standard input.

    Returns:
        The common directory of ``files``, ``-`` counting as the current
        directory.
    """
    directories = [Path.cwd() if file == "-" else Path(file).resolve().parent for file in files]
    return Path(os.path.commonpath(directories))


def find_config(start: Path) -> Config:
    """Find, read and check the configuration for the crontabs in ``start``.

    The search goes up from ``start`` and stops at the first configuration
    file, a project root or the filesystem root. A ``pyproject.toml`` only
    counts if it has a ``[tool.crontab-lint]`` table. If none is found, the
    user configuration file is the fallback. Each file is read once.

    Args:
        start: The directory where the search starts.

    Returns:
        The configuration, without a file if there is none.

    Raises:
        ConfigError: A file on the way cannot be read, or the one found is
            invalid.
    """  # noqa: DOC502 - ruff only sees the raise statements of the body.
    for directory in (start, *start.parents):
        for name in FILE_NAMES:
            path = directory / name
            if path.is_file() and (table := _read(path)) is not None:
                return _load(path, table)
        if any((directory / root).exists() for root in _PROJECT_ROOTS):
            break
    user = user_config()
    return _load(user, _read(user) or {}) if user.is_file() else Config()


def user_config() -> Path:
    """Return the path of the user configuration file, which may not exist."""
    # An empty variable counts as unset, as in the XDG Base Directory spec.
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "crontab-lint.toml"


def load_config(path: Path | None = None, *, files: Sequence[str] = ("-",)) -> Config:
    """Read and check the configuration for some crontabs.

    Args:
        path: The configuration file, such as from ``--config``, or ``None``
            to search for it from the common directory of ``files``.
        files: The crontabs to lint, ``-`` being standard input.

    Returns:
        The configuration: the file it comes from, its settings, and the
        diagnostics about the rule codes it names.

    Raises:
        ConfigError: The file cannot be read or is invalid.
    """  # noqa: DOC502 - ruff only sees the raise statements of the body.
    if path is None:
        return find_config(search_start(files))
    return _load(path, _read(path) or {})


def _load(path: Path, settings: dict[str, TomlValue]) -> Config:
    """Check the settings read from ``path``.

    Args:
        path: The configuration file, for the error messages.
        settings: Its settings, as ``tomllib`` reads them.

    Returns:
        The configuration.

    Raises:
        ConfigError: The settings are invalid.
    """
    for key in settings:
        if key not in KEYS:
            raise ConfigError(f"{path}: unknown key {key!r} (expected one of: {', '.join(KEYS)})")

    dialect = settings.get("dialect")
    if dialect is not None and (not isinstance(dialect, str) or dialect not in DIALECTS):
        raise ConfigError(f"{path}: dialect must be one of: {', '.join(DIALECTS)}")

    operations: list[Operation] = []
    diagnostics: list[Diagnostic] = []
    for key in ("disable", "enable"):
        for selector in _strings(path, settings, key):
            parsed, diagnostic = parse_selector(selector, disable=key == "disable")
            if diagnostic is not None and diagnostic.severity is Severity.ERROR:
                raise ConfigError(f"{path}: {diagnostic.message} in {key}")
            if diagnostic is not None:
                diagnostics.append(diagnostic)
            operations += parsed
    checked = Settings(
        dialect=DIALECTS[dialect] if dialect is not None else None,
        system=_boolean(path, settings, "system"),
        rules=tuple(operations),
        verbose=_boolean(path, settings, "verbose"),
    )
    return Config(path, checked, tuple(diagnostics))


def _read(path: Path) -> dict[str, TomlValue] | None:
    """Return the settings of ``path``, or ``None`` for a ``pyproject.toml`` without any."""
    try:
        with path.open("rb") as file:
            settings: dict[str, TomlValue] = tomllib.load(file)
    except OSError as exc:
        raise ConfigError(f"{path}: {exc.strerror}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: {exc}") from exc
    if path.name != "pyproject.toml":
        return settings
    tool = settings.get("tool")
    table = tool.get("crontab-lint") if isinstance(tool, dict) else None
    return table if isinstance(table, dict) else None


def _boolean(path: Path, settings: dict[str, TomlValue], key: str) -> bool | None:
    value = settings.get(key)
    if value is not None and not isinstance(value, bool):
        raise ConfigError(f"{path}: {key} must be true or false")
    return value


def _strings(path: Path, settings: dict[str, TomlValue], key: str) -> Sequence[str]:
    value = settings.get(key, [])
    if not _is_strings(value):
        raise ConfigError(f"{path}: {key} must be a list of rule codes or prefixes")
    return value


def _is_strings(value: TomlValue) -> TypeGuard[list[str]]:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)
