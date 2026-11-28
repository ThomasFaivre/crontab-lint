# Maintaining

Tasks of the repository owner: settings and dependency updates.
Working on the code is described in [DEVELOPMENT.md](DEVELOPMENT.md).

## Repository settings

Enable Dependabot security updates: on the repository page, click Settings,
then Advanced Security in the sidebar, then Enable next to "Dependabot security
updates". The version updates of `.github/dependabot.yml` need nothing more,
but the security updates are not driven by that file.

Protect `main` with a ruleset, so that a pull request, such as one from
Dependabot, cannot be merged while the CI fails. In Settings, click Rulesets in
the "Code, planning, and automation" part of the sidebar, then New ruleset, then
New branch ruleset. Name it, add `main` (the default branch) with "Add a target"
under Target branches, check "Require status checks to pass before merging", add
the names of the CI jobs with the + icon, and click Create.

## Dependency updates

Dependabot opens a pull request each month for each new version of a locked dev
tool (`uv.lock`) or of an action of the workflow (`ci`). Security updates come
as soon as an advisory is published. For each pull request:

- Wait for the CI.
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

Then run the checks as for a pull request: `uv run tox`.
