# Configuration

RepoWright reads TOML from:

1. `--config PATH`, when provided.
2. `REPOWRIGHT_CONFIG`, when set.
3. `$XDG_CONFIG_HOME/repowright/config.toml`.
4. `~/.config/repowright/config.toml`.

Run `rw init` to create a starter configuration. Existing files are not
overwritten unless `--force` is used.

## Discovery

```toml
[discovery]
roots = ["~/Projects", "~/Work"]
max_depth = 4
follow_nested_repos = false
```

`roots` are scanned for Git repositories and common project manifests. Dependency
and build directories are skipped. Set `follow_nested_repos = true` for nested
repositories inside larger Git repositories.

`REPOWRIGHT_ROOTS` overrides configured roots. The legacy `PROJECT_ROOTS`
environment variable is also supported. Use the operating system path separator
between entries.

## Launchers

```toml
[launch]
editor = ""
terminal = ""
git_gui = "lazygit"
```

Empty editor and terminal values use auto-detection. A configured command can
include `{path}`:

```toml
[launch]
editor = "code --reuse-window {path}"
terminal = "kitty --directory {path}"
git_gui = "lazygit"
```

Environment overrides are available as `REPOWRIGHT_EDITOR` and
`REPOWRIGHT_TERMINAL`.

On Omarchy, a fully explicit setup can use:

```toml
[launch]
editor = "omarchy-launch-editor {path}"
terminal = "uwsm-app -- xdg-terminal-exec --dir={path}"
```

The public defaults do not require Omarchy.

## Verification

```toml
[verification]
enabled = true
commands = ["python -m unittest", "npm run lint"]
```

Commands run sequentially in the project directory. Any failure stops shipping
before files are staged.

When `commands` is empty, RepoWright detects verification from the project:

1. An executable `scripts/check.sh`.
2. The `test` script in `package.json`, using the detected package manager.
3. `pytest` configuration or a `tests` directory in a Python project.
4. `Cargo.toml`, `go.mod`, or a `check`/`test` target in a `Makefile`.

Projects with no known verification command are still shippable; the preview
simply reports no verification. Run the same checks without committing with
`rw check`. Use `--no-verify` on `save` and `ship` when verification is
intentionally unnecessary.

## Publishing

```toml
[publish]
visibility = "private"
owner = ""
protocol = "auto"
ssh_alias = ""
```

- `visibility`: `private` or `public`.
- `owner`: an optional GitHub user or organization. When empty, RepoWright asks
  `gh` for the authenticated account.
- `protocol`: `auto`, `https`, or `ssh`.
- `ssh_alias`: optional. When set, RepoWright uses
  `git@ALIAS:OWNER/REPO.git`.

Repository owner environment overrides:

- `REPOWRIGHT_GITHUB_OWNER`
- `PROJECT_GITHUB_OWNER` for legacy workflows

## Releases

```toml
[release]
version_files = []
changelog = "CHANGELOG.md"
tag_prefix = "v"
```

- `version_files`: paths to keep in sync. When empty, RepoWright detects
  `package.json`, `manifest.json`, `pyproject.toml`, `Cargo.toml`, and a matching
  `src/<name>/__init__.py`. All detected versions must agree.
- `changelog`: changelog updated by `rw release`. Pass `--no-changelog` to skip.
- `tag_prefix`: prefix for release tags, so `0.2.0` becomes `v0.2.0`.

`rw release` refuses to run with a dirty working tree or an existing tag. It
runs verification before changing version files, and restores them if the
commit fails. Release commits and tags stay local unless `--push` is passed.

## Private docs

Private build briefs are optional.

```toml
[docs]
root = "~/DeveloperDocs"
owner = ""
```

Set `owner` only when the external `devdocs` tool should initialize a project's
private documentation link. Normal `rw docs` only opens the project's existing
`docs` path and does not require `devdocs`.
