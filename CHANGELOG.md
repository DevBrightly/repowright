# Changelog

All notable changes to RepoWright are documented here. The project follows
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-09

### Added

- `rw undo` takes back the last local save before it was sent, keeping the
  changes in place.
- `install.sh` and `install.ps1` install RepoWright with uv on macOS, Linux,
  and Windows, adding uv when needed. Both support `--dry-run` and installing a
  pinned version or a local checkout.
- `rw` with no arguments now opens a guided start screen: your projects, a
  short list of everyday actions, and a plain-language path in.
- `rw help all` lists every command. `rw help COMMAND` shows one command's help.
- `rw check` runs detected or configured verification without staging or
  committing.
- `rw release` bumps every version file, updates the changelog, runs
  verification, commits, and tags. `--push` also pushes the commit and tag.
- `rw pr create`, `rw pr status`, and `rw pr merge` create and inspect pull
  requests, gate merges on checks, and return to the default branch afterwards.
- `rw save --only PATH` and `--patch` (also on `ship`) keep unrelated work out of
  the commit.
- `[release]` configuration for version files, changelog, and tag prefix.
- Verification auto-detection for project check scripts, Python, Cargo, Go, and
  Makefiles.

### Changed

- The default help now shows only everyday commands: `list`, `status`, `open`,
  `doctor`, `init`, `check`, `help`, `save`, `ship`, and `undo`. Advanced
  commands still work and are listed by `rw help all`.
- Output uses plain language: "unsaved changes" instead of "dirty", "send"
  instead of "push", "save" instead of "commit", and "checks" instead of
  "verification". Errors end with the next command to run.
- `rw list` columns and totals now say "CHANGES", "unsaved", "to send", "to get",
  "local only", and "not a repo".
- Configuration validates booleans, integers, lists, and text values instead of
  accepting loosely coerced values.
- `rw cd` without shell integration now explains how to enable it instead of
  failing with an argument-parsing error.
- `rw init` and the installers now print the one-line shell setup for `rw cd`
  (or the PowerShell `Set-Location` alternative).

## [0.1.1] - 2026-11-26

### Changed

- Redesigned `rw list` with semantic worktree and synchronization state,
  terminal-aware paths, restrained color, and collection totals.
- `rw status` without a project name now uses the same overview.

### Added

- `rw list --paths` to force the path column on narrow terminals.
- `rw list --no-color` and the standard `NO_COLOR` environment variable.

## [0.1.0] - 2026-11-26

### Added

- RepoWright package and `rw` command.
- `repowright`, `projects`, and `project` command aliases.
- Portable TOML configuration with XDG defaults.
- Ranked fuzzy project matching and interactive ambiguity picker.
- Current Git project detection.
- One-review, one-confirmation `ship` flow.
- Dry-run support for shipping.
- Package-manager and configured verification commands.
- Portable GitHub publishing with authenticated-owner detection.
- Public-repository sensitive filename checks.
- Shell initialization and Bash, Zsh, and Fish completion output.
- Tests, CI, issue templates, contribution guidance, and security policy.
