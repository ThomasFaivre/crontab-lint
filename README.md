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

## Development

See [DEVELOPMENT.md](https://github.com/ThomasFaivre/crontab-lint/blob/main/DEVELOPMENT.md).
