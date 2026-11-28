# crontab-lint

[![PyPI](https://img.shields.io/pypi/v/crontab-lint.svg)](https://pypi.python.org/pypi/crontab-lint)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](https://github.com/ThomasFaivre/crontab-lint/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/ThomasFaivre/crontab-lint/blob/main/LICENSE)
[![CI](https://github.com/ThomasFaivre/crontab-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/ThomasFaivre/crontab-lint/actions/workflows/ci.yml)

A linter for crontab files, aware of the differences between POSIX, Vixie cron
(Debian), cronie (RHEL) and BusyBox.

## Getting started

### Installation

crontab-lint needs Python 3.11 or later and has no dependencies.

To use the command, install it as a tool, in its own environment.
With uv:

```sh
uv tool install crontab-lint
```

With pipx:

```sh
pipx install crontab-lint
```

To use it as a library too, install it in an activated virtual environment.
With uv:

```sh
uv pip install crontab-lint
```

With pip:

```sh
pip install crontab-lint
```

In a uv project, add it to the dependencies in `pyproject.toml`:

```sh
uv add crontab-lint
```

To install a specific version:

```sh
uv add "crontab-lint==0.1.0"
```

To install from GitHub:

```sh
uv tool install git+https://github.com/ThomasFaivre/crontab-lint
```

Add `@` and a tag to the URL to pin a release:

```sh
uv tool install git+https://github.com/ThomasFaivre/crontab-lint@v0.1.0
```

### Usage

```sh
crontab-lint mycrontab                          # lint a user crontab (POSIX)
crontab -l | crontab-lint --dialect vixie       # read from stdin (also: -)
crontab-lint --dialect cronie --system /etc/crontab /etc/cron.d/*
crontab-lint --disable W201,W5 mycrontab        # disable rules
crontab-lint --enable W mycrontab               # show warnings files disable
```

Diagnostics are printed as `file:line:column: CODE: message`:

```text
<stdin>:2:1: E304: minute value 61 out of range 0-59
<stdin>:3:17: W501: unescaped '%' in command: cron turns it into a newline and sends the rest to stdin (write '\%' for a literal percent)
```

The exit status tells whether something was found:

| Code | Meaning |
| --- | --- |
| 0 | No issues |
| 1 | At least one error, warning, note or style issue |
| 2 | Usage error, or a file could not be read (missing, not UTF-8, ...) |

## Rules

Each problem has a stable code such as `W201`. Its letter gives the severity:

| Letter | Severity | Meaning |
| --- | --- | --- |
| `E` | error | cron rejects the line |
| `W` | warning | cron accepts it, but it is risky or does not do what it seems to |
| `N` | note | the behavior depends on how cron was built: check it by hand |
| `S` | style | valid and working, but it could be written more simply |

Its first digit gives the part of the crontab it checks:

| Class | Covers |
| --- | --- |
| `x1xx` | file and line structure |
| `x2xx` | environment variables |
| `x3xx` | schedule |
| `x4xx` | user field (system crontabs) |
| `x5xx` | command |
| `x9xx` | linter directives |

See [RULES.md](https://github.com/ThomasFaivre/crontab-lint/blob/main/RULES.md) for the list of rules.

## Configuration

Three places configure the linter. From the weakest to the strongest: the
configuration file sets the project defaults, the directives in a crontab
override them for that file, and the command line overrides both.

### Dialects

Cron implementations disagree on the syntax, so the linter checks against one
of them, set with `--dialect`, a `dialect=` directive or the configuration file:

| Dialect | Implementation |
| --- | --- |
| `posix` (default) | Portable subset of the POSIX `crontab` spec: numbers, lists and ranges only; no steps, names, `@` schedules nor variables |
| `vixie` | Vixie cron, as shipped by Debian and Ubuntu (package `cron`) |
| `cronie` | cronie (RHEL, Fedora, Arch, SUSE): adds `~` random ranges, `-` no-log prefix, `-n`, `CRON_TZ`, `RANDOM_DELAY` |
| `busybox` | BusyBox `crond` (Alpine, embedded): no `%` handling, `#` ends the line, trailing `\` joins lines, only MAILTO/SHELL/PATH, no system crontabs |

### Configuration file

The linter looks for `crontab-lint.toml`, `.crontab-lint.toml`, then a
`pyproject.toml` with a `[tool.crontab-lint]` table, starting from the common
directory of the crontabs given on the command line (the current directory for
standard input). If none is there, it looks in the parent directories. It stops
at the first file found, at the root of a project (a directory holding `.git`
or `.hg`), or at the root of the file system.

If it finds none, it reads the user configuration file
`$XDG_CONFIG_HOME/crontab-lint.toml` (`~/.config/crontab-lint.toml` if
`XDG_CONFIG_HOME` is not set), if it exists. Only one file is read: the files are not merged.
`--config PATH` reads that file and looks for no other, and `--verbose` tells
which file is used.

```toml
dialect = "vixie"     # default: posix
system = false        # lint system crontabs, with a user field
verbose = false       # print more information, such as the configuration file used
disable = ["W201", "S"]
enable = ["S305"]     # applied after disable, so it wins
```

In a `pyproject.toml`, the same keys go in the `[tool.crontab-lint]` table.
[`config/crontab-lint.example.toml`](https://github.com/ThomasFaivre/crontab-lint/blob/main/config/crontab-lint.example.toml)
lists them all with their default values.

A JSON Schema, [`config/crontab-lint.schema.json`](https://github.com/ThomasFaivre/crontab-lint/blob/main/config/crontab-lint.schema.json),
describes the file, so that an editor with a TOML language server (Taplo, also
known as Even Better TOML) can complete the keys and report the wrong ones. Point
to it with a comment on the first line of the file:

```toml
#:schema https://raw.githubusercontent.com/ThomasFaivre/crontab-lint/main/config/crontab-lint.schema.json
```

### Directives

Comment lines starting with `# crontab-lint:` configure the linter for one
crontab:

```crontab
# crontab-lint: dialect=cronie
# crontab-lint: disable=W201,S3 enable=S301
# crontab-lint: disable-next-line=W501 # legacy job
0 0-23 * * * date +%F > /tmp/today
```

- `dialect=NAME` sets the dialect for the whole file, unless `--dialect` is
  given, e.g. to check portability to another cron.
- `disable=CODES` disables rules from the next line to the end of the
  file, unless `enable=CODES` re-enables them.
- `disable-next-line=CODES` disables rules for the next line only.

CODES is a comma-separated list of rule codes or prefixes: `W2` means all the
warnings of class 2 (environment variables), `E` all errors. When several match
a code, the last one wins. A word starting with `#` starts a note, as on the
last directive above. A `disable` that suppresses nothing is reported (W901).
There is no end-of-line form: cron would take it as part of the command.

### Command-line options

| Option | Effect |
| --- | --- |
| `FILE ...` | Crontabs to lint; standard input if none is given or for `-` |
| `--dialect NAME` | Cron implementation, overriding the directives and the configuration file |
| `--system`, `--no-system` | Lint system crontabs (`/etc/crontab`, `/etc/cron.d/*`), whose entries have a user field, or not |
| `--disable CODES` | Disable rules in all the files, even where a directive or the configuration file enables them |
| `--enable CODES` | Enable rules in all the files, even where a directive or the configuration file disables them |
| `--config PATH` | Read this configuration file rather than looking for one |
| `-v`, `--verbose`, `--no-verbose` | Print more information, such as the configuration file used, or not |
| `--list-rules` | List the rules and exit |
| `-V`, `--version` | Print the version and exit |

`--disable` and `--enable` can be repeated, and the last one matching a code
wins: `--enable W` shows all the warnings, and `--disable W --enable W201`
shows W201 but no other warning.

## Development

See [DEVELOPMENT.md](https://github.com/ThomasFaivre/crontab-lint/blob/main/DEVELOPMENT.md).
