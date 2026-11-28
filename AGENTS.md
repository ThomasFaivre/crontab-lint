# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project

`crontab-lint` is a Python CLI that lints crontab files.

- Source code: `src/crontab_lint/` (src layout, `uv_build` backend)
- CLI entry point: `crontab_lint.cli:main` (also runnable as `python -m crontab_lint`)
- Tests: `tests/` (pytest)
- Integration tests: `tests/integration/`, running the real cron of each
  dialect in Docker (one `<dialect>.Dockerfile` each); `probe.sh` there runs
  a crontab under one of them, see `DEVELOPMENT.md`
- Configuration file: its JSON Schema and an example with the default values
  are in `config/` (`tests/test_schema.py` checks them against the code)
- Sample crontabs: `tests/data/<dialect>[-system][-broken].crontab`, one clean
  and one broken per dialect; the expected output of the broken ones is in the
  `.out` file next to them (review it by hand when it changes)
- Documentation: `docs/`, built with Sphinx; its pages include the Markdown
  files, and `docs/api.md` lists the modules of the API reference
- All tool configuration lives in `pyproject.toml`

Modules:

- `dialects.py`: `Dialect` flags describing each cron implementation
- `syntax.py`: the crontab model and its parser, which reports what prevents
  reading an entry
- `fields.py`: the 5 time fields and their parser, which reports invalid items
- `linter.py`: entry point `lint()`, which parses, runs the checks on each
  node of the parsed crontab and applies the directives
- `directives.py`: `# crontab-lint:` directives (dialect, disable/enable)
- `config.py`: the configuration file (`crontab-lint.toml`, `pyproject.toml`)
- `rules/rule.py`: `Rule`, its kinds (`Check`, `ParseRule`) and status
- `rules/catalog.py`: `register()` and the `RULES` catalog
- `rules/run.py`: the functions that the parsers and the linter call to run
  the rules
- `rules/__init__.py`: exports the API of these three modules
- `rules/<class>/<code>.py`: one rule, which registers itself with the
  functions that find it, in the subpackage of its class (`layout`, `env`,
  `schedule`, `user`, `cmd`, `directives`); no other module imports it
- `diagnostics.py`: `Diagnostic`, `Severity` and output formatting
- `cli.py`: argument parsing, input reading, exit codes

Dialect behavior must come from primary sources (the POSIX spec, Debian's
cron, cronie and BusyBox source code), not from man pages alone: they are
sometimes wrong (e.g. Vixie's crontab(5) says names are not allowed in ranges,
but the code accepts `mon-fri`).

## Adding or retiring a rule

Follow the steps in `DEVELOPMENT.md`. Once released, codes are stable: never
renumber, remove or reuse one, deprecate it and then make it obsolete.

## Tooling

Use `uv` for everything; do not call `pip` or edit `.venv` by hand.

```sh
uv sync                                                    # install / update deps
uv add <pkg>                                               # runtime dependency
uv add --dev <pkg>                                         # dev dependency
uv run pytest                                              # tests
uv run pytest --cov                                        # tests, failing below 100% coverage
uv run pytest -m docker                                    # integration tests (Docker, slow)
uv run ruff check --fix .                                  # lint (also sorts imports; no isort)
uv run ruff format .                                       # format
uv run pyrefly check                                       # type check (strict preset)
uv run shellcheck tests/integration/*.sh                   # check the shell scripts
uv run shfmt -d tests/integration/*.sh                     # check their format (-w to fix it)
uv run pymarkdown scan .                                   # check the Markdown files
uv run --group docs sphinx-build -W docs docs/_build/html  # build the documentation
uv run tox                                                 # everything, on Python 3.11-3.13
uv run tox -e lint,type                                    # just lint + type check
```

## Before finishing a change

All of these must pass:

```sh
uv run ruff format --check . && uv run ruff check . && uv run pyrefly check \
    && uv run shellcheck tests/integration/*.sh && uv run shfmt -d tests/integration/*.sh \
    && uv run pymarkdown scan . && uv run pytest --cov
```

## Conventions

Follow the "Coding style" and "Commits" sections of `DEVELOPMENT.md`.
