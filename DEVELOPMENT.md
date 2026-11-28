# Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                                    # create .venv and install the dev tools
uv run crontab-lint --help                                 # run the command of the clone
uv run pytest --cov                                        # unit tests, failing below 100% coverage
uv run ruff check .                                        # lint
uv run ruff format --check .                               # check the format
uv run pyrefly check                                       # type check
uv run pymarkdown scan .                                   # check the Markdown files
uv run --group docs sphinx-build -W docs docs/_build/html  # build the documentation
```

To run all the checks above, with the tests on Python 3.11 to 3.13:

```sh
uv run tox
```

To try the command outside the project environment, install it from the
clone as a tool. With `--editable`, it runs the code of the clone, so that
changes take effect without installing again:

```sh
uv tool install --editable .
```

Or with pipx:

```sh
pipx install --editable .
```

## Coding style

ruff, pyrefly and the tests check most of the style. On top of that:

- The minimum supported Python is 3.11, so use the modern syntax (`X | None`,
  `collections.abc`).
- Annotate all the code, as pyrefly runs with its strict preset. Avoid `Any`
  and `# type: ignore` unless there is no other way, and explain why in a
  comment.
- Public functions and classes have a Google-style docstring. A function's
  docstring is either one line, or a summary followed by every section that
  applies: `Args:` for all the parameters, `Returns:` and `Raises:`. ruff
  checks the `Returns:`, `Yields:` and `Raises:` sections, but not that
  `Args:` is there.
- The fields of a dataclass and the members of an enum are described by an
  attribute docstring, a string right after them, rather than by an
  `Attributes:` section or a comment: language servers show it on hover, and
  Sphinx shows it in the API reference.
- Prefer `pathlib` to `os.path`.
- The runtime only uses the standard library, unless there is a strong reason
  for a dependency.
- Every behavior change comes with new or updated tests.
- Don't silence a ruff rule globally for one spot: use a targeted
  `# noqa: CODE`.

## Tests

The tests must cover all the code and all its branches: below 100%,
`pytest --cov` fails.

## Continuous integration

GitHub Actions runs the checks on each push to `main` and on each pull
request, as defined in `.github/workflows/ci.yml`: ruff, pyrefly and
pymarkdown, the build of the documentation, and the unit tests on each
supported Python version.

## Documentation

The documentation is built with [Sphinx](https://www.sphinx-doc.org) from
`docs/`. Its pages include the Markdown files of the repository with
[MyST](https://myst-parser.readthedocs.io), so that they are written once, and
the API reference comes from the docstrings. A new module goes in
the list of `docs/api.md`. The README links to the other files with absolute
URLs, as PyPI also shows it. Read the Docs builds the documentation as described
in `.readthedocs.yaml`.

The documentation needs Python 3.13 or later, like Sphinx 9.2: the `docs`
dependency group is empty on older versions. `.python-version`, the CI, tox and
Read the Docs all use 3.13.

## Dependencies

`uv.lock` pins the exact version of every package, and `uv sync` installs
them, so nothing changes until the lock is updated. Only the dev tools are
locked, as the package has no runtime dependency, and the users never see the
lock: installing crontab-lint only reads the version ranges of
`pyproject.toml`.

Dependabot, configured in `.github/dependabot.yml`, opens a pull request each
month for each new version of a locked package or of an action of the
workflow. Security updates do not wait: they open a pull request as soon as an
advisory affects a locked version.

To update the lock by hand:

```sh
uv tree --outdated             # show the locked packages with newer versions
uv lock --upgrade-package ruff # upgrade one of them
```

## Commits

### Splitting

Each commit has one goal, and every hunk serves it. Each commit builds and
passes the checks on its own, so that `git bisect` works and any commit can
be reverted alone.

- Put the tests in the same commit as the code they test.
- When fixing a pattern, fix every case of it, or say in the message why the
  other cases are not a problem.
- Add the new code first, then remove each old item in its own commit.
- Give a rename, a move or a style change its own commit. If it is very small,
  put it in the commit that needs it, whichever is easier to review.
- Keep a fix found during other work small and separate, so that it can be
  cherry-picked.

### Title

Titles follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/):
`type(scope): description`, for example `fix(linter): W301 reported for a step from 1`.

- The type is `feat` for a change users see, such as a new rule or option, and
  `fix` for a bug fix. The other types are `build` (packaging, dev tools),
  `ci` (GitHub workflows), `docs`, `perf`, `refactor`, `style`, `test` and
  `chore`. Dependency updates, such as those of Dependabot, are `chore(deps)`.
- The scope is optional. It is a noun naming the part of the project, such as
  the module (`linter`, `config`, `cli`) or the directory (`integration`).
- A breaking change gets a `!` before the colon, such as `feat(cli)!:`, and
  the body tells what users must change. Making a rule obsolete or changing an
  exit status is a breaking change.
- If a commit fits more than one type, split it.
- The titles of the `feat`, `fix` and `perf` commits become the lines of
  `CHANGELOG.md`, with git-cliff: write them for users.
- The description is lowercase and imperative, with no dot at the end. Keep
  the whole title under 52 characters if possible, and rarely over 60. The
  description of a fix says what goes wrong, not how it is fixed.

### Body

Write a body unless the change is very small, wrapped at 72 columns. Describe
the current state in the present tense, then what the commit adds: the
context, the problem and the solution, in a few sentences each. Avoid the past
tense.

- Keep the reason, the design choices, the facts about cron or another tool,
  a change in behavior and its cost, and a side effect the reader would not
  expect.
- Name the alternative a reviewer would expect, and why it was rejected.
- Explain every number and every removal.
- Refer to another commit as `commit <sha12> ("<subject>")`.
- Do not list the added functions, fields or files: the diff shows them.

Short sentences in simple English are best, as not all readers are native
speakers. Ten lines of text is fine, twenty is often too much.

### Trailers

Sign off every commit with `git commit -s`, which adds a `Signed-off-by`
line. The trailers, which Conventional Commits calls footers, go in one block
and in this order: `Closes:`, `Suggested-by:`, `Fixes:`, `Link:`,
`Co-developed-by:`, `Signed-off-by:`, `Reviewed-by:`, `Tested-by:` and `Cc:`.

- `Closes: #12` names the GitHub issue the commit resolves: GitHub closes it
  when the commit reaches `main`.
- Add one `Fixes:` for each commit that caused the bug, as
  `Fixes: <sha12> ("<subject>")` with the subject copied exactly. It names a
  commit, not an issue: use `Closes:` for the issue.

For example:

```text
ci: publish releases to PyPI from a version tag

The package is not on PyPI, and nothing describes how to release it.

Add a release workflow, run when a vX.Y.Z tag is pushed. It builds the
package, checks that it installs, and publishes it with trusted
publishing: PyPI accepts the upload from this workflow in the pypi
environment, so no token is stored. An API token would also work, but
it is a long-lived secret to keep and rotate. [...]

Signed-off-by: Jane Doe <jane@example.org>
```
