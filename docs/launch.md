# Public launch checklist

This file keeps the repository's public presentation consistent when it is ready
to publish.

## Suggested GitHub description

> Find, open, ship, and publish local projects from one small CLI.

## Suggested topics

`cli`, `git`, `github`, `developer-tools`, `developer-productivity`,
`project-management`, `python`, `workflow`, `shell`, `open-source`

## Before publishing the repository

- Confirm the final GitHub owner and update project URLs.
- Run tests on Linux, macOS, and Windows CI.
- Test install and upgrade using `uv tool` and `pipx`.
- Create a short terminal recording or animated GIF for the README.
- Add CI and current-release badges after the first public workflow run.
- Confirm the package name on PyPI immediately before release.
- Create the first tagged release and attach release notes.
- Enable GitHub Discussions only when there is enough traffic to maintain them.

## First release announcement

Lead with the user's job, not the implementation:

> I kept losing time finding projects, remembering paths, and repeating the same
> Git sequence. RepoWright turns that into `rw ship project -m "message"`: one
> fuzzy project query, one review, one confirmation.

Include:

- The one-command shipping demo.
- Configurable project roots.
- Current-project detection.
- Ambiguous-name picker.
- Portable GitHub publishing with no personal SSH assumptions.
- Clear install and issue-reporting links.

## Ongoing maintenance

- Label beginner-friendly issues and maintain a small `good first issue` backlog.
- Respond to bug reports with reproduction status.
- Keep changelog entries user-facing.
- Run tests and packaging checks before each release.
- Avoid adding integrations to the core without a portable fallback.
- Preserve `project` and `projects` aliases while they remain inexpensive.
