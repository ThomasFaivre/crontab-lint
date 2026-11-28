# Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync                     # create .venv
uv run crontab-lint --help  # run the command of the clone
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
