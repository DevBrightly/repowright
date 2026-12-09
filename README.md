<p align="center">
  <a href="https://repowright.vercel.app">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
      <img src="assets/logo.svg" width="84" alt="RepoWright logo">
    </picture>
  </a>
</p>

<h1 align="center">RepoWright</h1>

<p align="center"><strong>Craft locally. Ship cleanly.</strong></p>

<p align="center">
  Find, open, check, save, and ship your projects from one small terminal tool.
</p>

<p align="center">
  <a href="https://repowright.vercel.app"><img src="https://img.shields.io/badge/website-repowright.vercel.app-1c62c9" alt="Website"></a>
  <a href="https://pypi.org/project/repowright/"><img src="https://img.shields.io/pypi/v/repowright?label=PyPI" alt="PyPI version"></a>
  <a href="https://pypi.org/project/repowright/"><img src="https://img.shields.io/pypi/dm/repowright?label=downloads" alt="PyPI downloads"></a>
  <a href="https://pypi.org/project/repowright/"><img src="https://img.shields.io/pypi/pyversions/repowright?label=Python" alt="Supported Python versions"></a>
  <a href="https://github.com/DevBrightly/repowright/actions/workflows/ci.yml"><img src="https://github.com/DevBrightly/repowright/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://github.com/DevBrightly/repowright/blob/main/LICENSE"><img src="https://img.shields.io/github/license/DevBrightly/repowright" alt="License"></a>
</p>

<p align="center">
  <a href="https://repowright.vercel.app">Documentation</a> ·
  <a href="https://repowright.vercel.app/install.html">Install</a> ·
  <a href="https://pypi.org/project/repowright/">PyPI</a>
</p>

RepoWright is a local project manager and shipping workflow for people who have
too many repositories to keep in their head. Find any project without
remembering its path, jump into it, inspect it, commit it, push it, or publish
it to GitHub from one small CLI.

```text
$ rw ship recipe -m "add recipe search"

recipe-box · feat/search
4 unsaved change(s)
  M src/app/recipes/page.tsx
  M src/components/recipe-list.tsx
  A src/lib/search.ts
  M tests/recipes.test.ts

 4 files changed, 82 insertions(+), 17 deletions(-)

Save as: add recipe search
Checks: pnpm test
Send: feat/search → git@github.com:DevBrightly/recipe-box.git

Save these changes and send them to GitHub? [y/N]
```

One review screen. One normal confirmation. No path hunting and no sequence of Git
commands.

## Start here

You only need six commands to use RepoWright every day:

```bash
rw                       # see your projects and choose what to do
rw open                  # open a project
rw check                 # run its checks
rw save -m "what changed"  # save your work on this computer
rw ship -m "what changed"  # save your work and send it to GitHub
rw undo                  # take back the last save, before it was sent
```

Run `rw` with no arguments for a guided start. The default help shows these
commands; `rw help all` lists everything else. Work inside a project and leave
off its name.

## Why RepoWright

- Search projects from configured roots with short, ranked fuzzy names.
- Pick a project interactively when a query is ambiguous.
- Use the Git project containing your current directory with no project argument.
- Keep save, push, and ship separate when you need control.
- Run discovered verification before a commit in the optimized `ship` flow.
- Publish a project to GitHub without hard-coded owners or SSH aliases.
- Keep the core dependency-free and script-friendly with `--json`.
- Keep `project` and `projects` aliases for existing muscle memory.

## Install

macOS and Linux:

```bash
curl -LsSf https://raw.githubusercontent.com/DevBrightly/repowright/main/install.sh | sh
```

Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/DevBrightly/repowright/main/install.ps1 | iex
```

The installer adds `uv` when it is missing, then installs RepoWright in an
isolated environment with `uv tool install`. You do not need to manage Python
yourself.

Already have `uv` or `pipx`? These work after the first PyPI release:

```bash
uv tool install repowright
pipx install repowright
```

From a source checkout:

```bash
git clone https://github.com/DevBrightly/repowright.git
cd repowright
uv tool install .
```

The package installs all of these commands:

```text
rw
repowright
projects
project
```

Use `rw` everywhere in the documentation. After installing, run `rw doctor` to
check Git, the GitHub CLI, your config, and your project roots.

## Quick start

Create the starter config:

```bash
rw init
rw doctor
```

Then run `rw` on its own to see your projects and choose an action.

The default project root is `~/Projects`. Edit
`~/.config/repowright/config.toml` if your projects live elsewhere.

```bash
rw list
rw path recipe
rw open recipe
rw status recipe
```

`rw list` is terminal-aware. It uses the available width, shows paths when there
is room, and summarizes unsaved changes, work ready to send, work to get from
GitHub, projects that are local only, and projects that are not repos:

```text
RepoWright · 3 projects

PROJECT            BRANCH          CHANGES        SYNC
harbor-dashboard   main            ✓ clean        —
recipe-box         feat/search     ● 11 unsaved   2 to send
trail-cli          main            ✓ clean        local only

3 projects · 1 with unsaved changes · 1 ready to send · 1 not on GitHub
```

Use `--paths` to force paths on a narrow terminal or `--no-color` to disable
color for a specific command.

From outside a project, ship it by name:

```bash
rw ship recipe -m "add recipe search"
```

From inside a project, the name is optional:

```bash
rw ship -m "add recipe search"
```

Inspect the plan without staging, committing, or pushing:

```bash
rw ship recipe -m "add recipe search" --dry-run
```

## Matching projects

Matching is ranked rather than a raw substring search:

1. Exact name, title, or directory name.
2. Prefix match.
3. Word or token prefix.
4. Substring match.
5. Fuzzy match for small typos.

If multiple projects are equally strong matches, RepoWright opens an `fzf` picker
in an interactive terminal. In scripts, it exits with a clear ambiguity error
instead of guessing.

The current directory is preferred automatically when a command can operate on
"the current project".

## Commands

| Command | Purpose |
| --- | --- |
| `rw list` (`rw ls`) | List discovered projects and Git state |
| `rw status [project]` | Inspect one project or the whole collection |
| `rw path [project]` | Print only a project path |
| `rw current` | Print the current project path |
| `rw open [project]` | Open a project in the configured editor |
| `rw terminal [project]` | Open a terminal in a project |
| `rw git [project]` | Open the configured Git UI |
| `rw docs [project]` | Open project documentation |
| `rw check [project]` | Run detected or configured verification |
| `rw release [project] [bump]` | Bump versions, update the changelog, and tag |
| `rw pr create [project]` | Push the branch and open a pull request |
| `rw pr status [project]` | Show PR checks, reviews, and mergeability |
| `rw pr merge [project]` | Merge the PR and return to the default branch |
| `rw save [project]` | Review and create a local commit |
| `rw push [project]` | Push committed changes |
| `rw ship [project]` | Review, verify, commit, and push in one flow |
| `rw publish [project]` | Create and connect a GitHub repository |
| `rw doctor [project]` | Check config, tools, roots, and authentication |
| `rw brief` | Manage optional private build briefs |
| `rw completion bash` | Print shell completion |
| `rw shell-init zsh` | Print shell integration, including `rw cd` |

Use `rw COMMAND --help` for flags and examples.

## Shipping behavior

`rw ship` is the optimized path:

1. Resolve the project, preferring the current Git repository.
2. Build a review from `git status`, the diff summary, verification, commit
   message, and push destination.
3. Ask one confirmation question.
4. Run verification.
5. Stage and commit.
6. Push the current branch.

If verification fails, nothing is staged or committed. If the push fails, the
new commit remains safe on your machine. `--yes` skips the normal confirmation
for trusted scripts, and `--dry-run` never mutates anything.

`rw save` and `rw push` remain separate for workflows that need two explicit
steps.

### Staging only what belongs in the commit

`save` and `ship` stage the whole working tree by default. To keep unrelated
work out of the commit, list paths or choose hunks interactively:

```bash
rw save -m "add recipe search" --only src/search.py --only tests/test_search.py
rw save -m "add recipe search" --patch
```

The same flags work with `ship`.

## Checking and releasing

Run the project's verification without staging or committing:

```bash
rw check
rw check recipe
```

RepoWright uses `verification.commands` when configured. Otherwise it detects a
project check script, `package.json`, Python, Cargo, Go, or a Makefile target.

`rw release` bumps every version file, moves the changelog entries under the new
version, runs verification, commits, and tags:

```bash
rw release patch
rw release minor --push
rw release recipe 1.2.0 --dry-run
```

It detects `package.json`, `manifest.json`, `pyproject.toml`, `Cargo.toml`, and
a matching `src/<name>/__init__.py`. If the files disagree, it stops before
changing anything. Release commits are local unless `--push` is passed.

## Pull requests

`rw pr` uses the authenticated `gh` CLI and targets the repository's default
branch:

```bash
rw pr create                       # push the branch, open a PR from the last commit
rw pr create -t "Title" -b "Body" --draft
rw pr status                       # checks, reviews, mergeability
rw pr status --json
rw pr merge                        # squash, delete the branch, return to the base
rw pr merge --wait                 # wait for running checks first
rw pr merge --merge              # or --rebase, --keep-branch
```

`create` refuses on the default branch or with uncommitted changes, and reuses
an existing PR instead of opening a duplicate. `merge` refuses drafts,
conflicts, failed checks, and pending checks unless `--wait` is passed. After a
merge it switches back to the default branch and fast-forwards. Both commands
support `--dry-run`.

## Publishing

```bash
rw publish recipe --private
rw publish recipe --private --push
rw publish recipe --public --description "A local recipe collection"
```

RepoWright detects the authenticated GitHub owner with `gh` unless `--owner` or
`publish.owner` is configured. It does not assume a personal SSH alias.

Public publishing checks for common sensitive files such as `.env`, private keys,
and credential files. Remove them or explicitly pass `--allow-sensitive` after
review.

Use `rw publish --help` for initial commits, remote protocol options, dry runs, and
non-interactive flags.

## Configuration

The default file is `~/.config/repowright/config.toml`:

```toml
[discovery]
roots = ["~/Projects"]
max_depth = 4
follow_nested_repos = false

[launch]
editor = ""
terminal = ""
git_gui = "lazygit"

[verification]
enabled = true
commands = []

[publish]
visibility = "private"
owner = ""
protocol = "auto"
ssh_alias = ""

[release]
version_files = []
changelog = "CHANGELOG.md"
tag_prefix = "v"

[docs]
root = "~/DeveloperDocs"
owner = ""
```

See [the configuration reference](docs/configuration.md) for command templates,
per-workflow verification, environment overrides, and legacy Omarchy examples.

## Shell integration

Add this to your shell configuration if you want `rw cd project-name`:

```bash
eval "$(rw shell-init zsh)"   # bash, zsh, or fish
```

Without this setup, `rw cd` explains how to enable it. `rw path` still prints a
project path without changing directories.

Add shell completion:

```bash
eval "$(rw completion zsh)"   # bash, zsh, or fish
```

## Safety model

- Normal `ship`, `save`, `push`, and `publish` flows confirm before mutation.
- `--yes` is explicit consent for non-interactive use.
- `--dry-run` is available for ship and publish.
- Public repository creation checks common credential filenames first.
- `ship` preserves the user's existing index state if commit creation fails.
- RepoWright never pushes or publishes in the background.

## Platform support

Linux and macOS are the primary supported platforms. Windows has portable config,
discovery, Git, GitHub CLI, and command-line paths, but terminal and editor
launching should still be treated as early support until it has broader testing.
Launchers are configurable when auto-detection does not match your desktop.

## Development

RepoWright has no runtime dependencies outside Python 3.11+ and the external
commands needed for the operation you choose.

```bash
./scripts/check.sh
PYTHONPATH=src python -m repowright --help
```

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Bugs and
feature proposals belong in [GitHub Issues](https://github.com/DevBrightly/repowright/issues).

## Status

RepoWright is at `0.2.0`. The core is usable today, but the public API, config
schema, and platform adapters may evolve before `1.0`. See
[CHANGELOG.md](CHANGELOG.md) for the current release.
