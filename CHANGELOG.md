# Changelog

All notable changes to RepoWright are documented here. The project follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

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

- Configuration validates booleans, integers, lists, and text values instead of
  accepting loosely coerced values.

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
