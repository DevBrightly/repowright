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

When `commands` is empty, RepoWright runs the `test` script from `package.json`
using the detected package manager. Projects with no known verification command
are still shippable; the preview simply reports no verification.

Use `--no-verify` for an individual command when verification is intentionally
unnecessary.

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
