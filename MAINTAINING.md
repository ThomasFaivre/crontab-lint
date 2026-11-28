# Maintaining

Tasks of the repository owner: settings, dependency updates and releases.
Working on the code is described in [DEVELOPMENT.md](DEVELOPMENT.md).

## Repository settings

Enable Dependabot security updates: on the repository page, click Settings,
then Advanced Security in the sidebar, then Enable next to "Dependabot security
updates". The version updates of `.github/dependabot.yml` need nothing more,
but the security updates are not driven by that file.

Protect `main` with a ruleset, so that every change goes through a pull
request, and a pull request, such as one from Dependabot, cannot be merged while
the CI fails. In Settings, click Rulesets in the "Code, planning, and
automation" part of the sidebar, then New ruleset, then New branch ruleset. Name
it, add `main` (the default branch) with "Add a target" under Target branches,
and check:

- "Require a pull request before merging", with 0 required approvals: GitHub
  does not let the author of a pull request approve it.
- "Require status checks to pass before merging", then add the checks of
  `.github/workflows/ci.yml` with "Add checks": `lint`, `test (3.11)`,
  `test (3.12)`, `test (3.13)` and `integration`. GitHub names a check after
  its job, with the matrix value in parentheses, and the form only offers the
  checks that have already run, so the CI must have run once. Update this list
  when a job or a Python version changes. The release checks run only on a
  tag: requiring them would block every pull request.

Keep "Restrict deletions" and "Block force pushes", which are checked by
default, and leave the bypass list empty: a bypass lets its members push to
`main` directly. Then click Create.

## Dependency updates

Dependabot opens a pull request each month for each new version of a locked dev
tool (`uv.lock`), of an action of the workflow (`ci`) or of a base image of the
integration tests (`tests/integration`). Security updates come as soon as an
advisory is published. For each pull request:

- Wait for the CI, which also runs the integration tests against the real crons.
- Dependabot cannot sign off its commits: amend them with `git commit --amend -s`
  before merging, or add the `Signed-off-by` line when squashing.

To update by hand, list the outdated packages, then upgrade all of them, or
only one. `--upgrade-package` upgrades the named package alone: its own
dependencies change only when its new version needs it.

```sh
uv tree --outdated
uv lock --upgrade                 # every package, the dependencies of the tools included
uv lock --upgrade-package ruff    # ruff only
```

Then run the checks as for a pull request: `uv run tox` and
`uv run pytest -m docker`.

## Releases

Pushing a version tag, such as `v0.2.0`, runs `.github/workflows/release.yml`,
which checks that the tag matches the version in `pyproject.toml`, builds the
package, checks that it installs, and publishes it on PyPI with trusted
publishing. No token is stored: PyPI accepts the upload because it comes from
that workflow file of this repository, running in the `pypi` environment.
Trusted publishing needs two settings:

- On GitHub, the `pypi` environment: in the repository Settings, click
  Environments and create it. Its settings can require an approval from a
  maintainer before each upload.
- On PyPI, the trusted publisher of the project: on the "Your projects" page,
  click Manage next to crontab-lint, then Publishing, and fill the GitHub form
  with the owner and name of this repository, the workflow file name
  `release.yml` and the environment name `pypi`. All the fields must match the
  repository and the workflow, so update the publisher when one of them is
  renamed.

To make a release:

1. Make sure that `main` is green, including the integration tests:
   `uv run tox` and `uv run pytest -m docker`.
2. Bump the version in `pyproject.toml`, which `crontab-lint --version` reads.
   `git-cliff --bumped-version` prints the version that the commits since the
   last tag call for:

   ```sh
   uv run git-cliff --bumped-version
   uv version --bump minor     # or major, or patch
   ```

   The rules deprecated or made obsolete since the last tag name the release
   that their pull request expected, in `deprecated_in` and `obsolete_in` of
   their module in `src/crontab_lint/rules/` and in the tables of `RULES.md`.
   Fix them if the version is another one.

3. Add the release to `CHANGELOG.md`, from the commits since the last tag.
   `pymarkdown fix` removes the extra blank line that `--prepend` leaves before
   the previous release:

   ```sh
   uv run git-cliff --unreleased --tag v0.2.0 --prepend CHANGELOG.md
   uv run pymarkdown fix CHANGELOG.md
   ```

   Then edit the new section for users: name the new rules with their codes,
   the rules whose severity changed, the deprecated or obsolete rules and the
   new options. Commit it with the version as `chore(release): 0.2.0`, a title
   that git-cliff leaves out of the changelog.

4. Tag the commit and push the tag:

   ```sh
   git tag -a v0.2.0 -m "crontab-lint 0.2.0"
   git push origin v0.2.0
   ```

5. Wait for the release workflow, and approve it if the environment requires
   it.

6. Create the release on GitHub from the tag, with the section of
   `CHANGELOG.md` as its notes.
