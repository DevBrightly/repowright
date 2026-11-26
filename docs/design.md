# Design

RepoWright has one job: reduce the distance between remembering a project and
doing the next useful thing with it.

## Principles

### Local first

Discovery, matching, and status inspection work without a network. Only publish,
push, and GitHub authentication require a remote.

### Review before mutation

Mutating workflows show the project, changes, verification, commit message, and
push destination together. The optimized path has one normal confirmation rather
than a chain of unrelated questions.

### Do not guess when ambiguity matters

Unique strong matches proceed. Equal candidates open a picker interactively or
fail clearly in scripts.

### Portable core, optional integrations

Git and GitHub are first-class. Omarchy, DeveloperDocs, LazyGit, `fzf`, and `gum`
remain optional adapters rather than hidden requirements.

### Scriptable output

Commands that produce project data should remain suitable for shell pipelines.
`rw path` prints only a path and `rw list --json` returns structured state.

## Module layout

- `discovery.py`: project scanning, matching, and selection.
- `gitops.py`: summaries, verification, save, push, and ship.
- `publish.py`: GitHub preflight and repository creation.
- `platform.py`: editor, terminal, and Git UI launchers.
- `config.py`: config loading and defaults.
- `cli.py`: argument parsing and user-facing command dispatch.

## Non-goals for 0.1

- Running or supervising application dev servers.
- Managing cloud infrastructure.
- Replacing Git or GitHub CLI.
- Automatically publishing without an explicit command or confirmation bypass.
- Hidden telemetry or background synchronization.
