# Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                                    # create .venv and install the dev tools
uv run crontab-lint --help                                 # run the command of the clone
uv run pytest --cov                                        # unit tests, failing below 100% coverage
uv run ruff check .                                        # lint
uv run ruff format --check .                               # check the format
uv run pyrefly check                                       # type check
uv run shellcheck tests/integration/*.sh                   # check the shell scripts
uv run shfmt -d tests/integration/*.sh                     # check the format of the shell scripts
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

## Adding a rule

1. Pick the class and the severity of the rule, as described in `RULES.md`,
   then the next free number in the table of its class. The deprecated and
   obsolete codes count as used.
2. Check the behavior of each dialect with the probe (see below), and record
   it as a case in `tests/integration/test_docker.py`. The severity may differ
   between dialects: cronie rejects a job without a command (E501), while
   Vixie cron runs an empty command (W503).
3. Write the rule in the subpackage of its class, in a module named after its
   code, such as `rules/schedule/w301.py`. The module registers the rule with
   its code and its summary, which is also the docstring of the module, in a
   variable named after the code, such as `W301`. Then it adds the functions
   that find it with `@W301.reads(NodeType)` (`tests/test_rules.py`
   checks). Most rules are a `Check`, whose functions read the parsed
   crontab, its entries or its time fields. A problem that prevents reading
   something is a `ParseRule` instead, whose functions read the nodes that a
   parser builds before reading them, such as `ValueSyntax` in `fields.py` or
   `Selector` in `directives.py`: subclasses of `ParseNode`, as the nodes of
   the parsed crontab are subclasses of `CheckNode`. No other module imports
   the rule modules.
   If the rule depends on the cron implementation, add a flag to `Dialect`
   rather than testing the dialect name.
4. Add it to the table of its class in `RULES.md`, in the order of `RULES`:
   errors, warnings, notes and then style rules (`tests/test_rules.py`
   checks).
5. Add unit tests with both matching and non-matching input, checking the
   column, for each dialect whose behavior differs.

## Retiring a rule

Rule codes are stable: a code is never removed, renumbered or reused, as users
name codes in their crontabs, configuration files and scripts. When a rule must
go, for example because its severity was wrong, it goes through two stages:

1. **Deprecated**, in a minor or major release: in the rule module, set
   `status=Status.DEPRECATED`, `replaced_by` to the code of the new rule if
   one will report the same problems, `deprecated_in` to the version of the
   next release, and `obsolete_in` to the major release planned to make it
   obsolete, if any. The rule is still reported, and its messages tell what
   will replace it and these releases. Move it to the deprecated rules table
   of `RULES.md`.
2. **Obsolete**, only in a major release, or a minor one before 1.0, as naming
   the code then fails: set `status=Status.OBSOLETE` and `obsolete_in` to the
   version of the next release, and stop reporting the code. The module only
   registers a plain `Rule` then (`tests/test_rules.py` checks that no other
   source file names the code). Move it to the obsolete rules table of
   `RULES.md`.

Both tables have the same columns: the code, the replacement (`none` if
there is none), the release that deprecated it (`unknown` if not known), the
release that makes it obsolete (`not planned` if not planned yet) and the
summary.

The version of the next release is a guess until the release: if the release
gets another version, the pull request that makes it fixes these versions.

A selector naming a deprecated rule gets a warning, and also applies to the
replacement. A selector naming an obsolete rule is an error that names the
replacement. `RULES.md` describes both for users.

## Configuration schema

`config/crontab-lint.schema.json` describes the configuration file, and
`tests/test_schema.py` checks it against the code. Its URL serves the schema
of `main`, while the configuration files written for any older release point
to it too: keep it backward compatible, so never remove or rename a key nor
narrow the values it accepts. A key that is no longer used stays in the schema.

## Coding style

ruff, pyrefly and the tests check most of the style. On top of that:

- The minimum supported Python is 3.11, so use the modern syntax (`X | None`,
  `collections.abc`).
- Annotate all the code, as pyrefly runs with its strict preset. Never use
  `object` as a type: give the real one, or a base class of the types, as
  `CheckNode` and `ParseNode` for the nodes that the rules read
  (`tests/test_typing.py` checks). Avoid `Any` and `# type: ignore` unless
  there is no other way, and explain why in a comment.
- Public functions and classes have a Google-style docstring. A function's
  docstring is either one line, or a summary followed by every section that
  applies: `Args:` for all the parameters, `Returns:` and `Raises:`. ruff
  checks the `Returns:`, `Yields:` and `Raises:` sections, but not that
  `Args:` is there.
- The fields of a dataclass and the members of an enum are described by an
  attribute docstring, a string right after them, rather than by an
  `Attributes:` section or a comment: language servers show it on hover, and
  Sphinx shows it in the API reference. ruff does not check it, so
  `tests/test_docstrings.py` does.
- Only `dialects.py` names a dialect. Elsewhere, the code tests a flag of
  `Dialect`, and the docstring of the flag tells which crons behave this way
  and why (`tests/test_dialects.py` checks).
- Prefer `pathlib` to `os.path`.
- The runtime only uses the standard library, unless there is a strong reason
  for a dependency.
- Every behavior change comes with new or updated tests.
- Don't silence a ruff rule globally for one spot: use a targeted
  `# noqa: CODE`.

## Tests

The unit tests in `tests/` check the linter against the `Dialect` flags of
each cron implementation. They run in less than a second and need nothing
but Python.

They cannot tell whether a flag matches what the real cron does. This is the
job of the integration tests and of the probe below, which run the real cron
of each dialect in Docker. The images are built from
`tests/integration/<dialect>.Dockerfile`: the base image of each one gives the
version of cron, and Dependabot keeps it up to date. They also include
[libfaketime](https://github.com/wolfcw/libfaketime) to run the daemons at a
chosen date.

The unit tests must cover all the code and all its branches: below 100%,
`pytest --cov` fails. A branch no input can reach, such as the default case of
a `match` covering every member of an enum, ends with `assert_never()`:
coverage ignores it, and pyrefly reports it if a member is not handled.

## Integration tests

```sh
uv run pytest -m docker
```

They are deselected by default because they need Docker and take about 20
seconds, plus the time to build the images the first time. They check two
things:

- The `crontab` command of Debian's cron and cronie rejects exactly the lines
  on which the linter reports an error. BusyBox is not checked this way, as
  its `crontab` command copies the file without checking it.
- Each daemon, started under faketime on six dates, runs the jobs of a table
  of schedules on the expected dates. The linter must report W301 for the
  same schedules and dialects as the table.

## Continuous integration

GitHub Actions runs the checks on each push to `main` and on each pull
request, as defined in `.github/workflows/ci.yml`: ruff, pyrefly,
shellcheck, shfmt and pymarkdown, the build of the documentation, the unit
tests on each supported Python version, and the integration tests.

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
month for each new version of a locked package, of an action of the workflow
or of a base image of the integration tests. Security updates do not wait: they
open a pull request as soon as an advisory affects a locked version.

To update the lock by hand:

```sh
uv tree --outdated             # show the locked packages with newer versions
uv lock --upgrade-package ruff # upgrade one of them
```

## Checking a cron behavior with the probe

Before adding a rule or a `Dialect` flag, check what the real cron does.
Reading the source code tells why, but it is easy to misread, and the probe
gives the answer in a few seconds:

```sh
printf '0 8 */2 * 1 echo ran >> /tmp/out\n' |
    tests/integration/probe.sh busybox 2026-06-02 08:00
```

The probe runs on the host and needs Docker: it runs the cron of the dialect
in a container, with the script `probe-container.sh`. It installs the crontab
read on its standard input with the `crontab` command of the dialect, then
starts the daemon 10 seconds before the given date and time (in UTC). Once
the jobs of that minute have started, it prints:

- whether `crontab` installed or rejected the file, with its error message;
- the files the jobs wrote in `/tmp`, with a carriage return shown as `\r`;
- the mail cron sent, as received by a fake `sendmail`;
- the daemon log, for example a `CMD` line for each job cron ran.

With `-v`, the daemon also logs how it parses the crontab. This is long, but
it shows how cron reads each field.

Some limits to keep in mind:

- The probe only shows the jobs of one minute. To check that a job does not
  run at all, run the probe at each minute it could match.
- Jobs should write their result in `/tmp`, as the probe only lists the files
  there.
- BusyBox did not call the fake `sendmail` in our tests, so the mail section
  stays empty for it.
- The probe computes the start time with GNU `date`.

Once the behavior is known, record it as a case in
`tests/integration/test_docker.py`, so that the knowledge is not lost and a
new version of cron that changes it is noticed.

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

## Contributions made with AI tools

Changes written with the help of an AI tool are welcome, as long as a human
reviewed them. As in the [Linux kernel](https://docs.kernel.org/process/coding-assistants.html),
only a human can sign off: an AI tool never adds a `Signed-off-by` line. The
person who signs off has read and understood every line, checked that the
change can be published under the license of the project, and takes
responsibility for it. `AGENTS.md` gives the instructions for AI coding
agents.
