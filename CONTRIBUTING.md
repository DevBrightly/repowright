# Contributing to RepoWright

Thanks for helping improve RepoWright.

## Before opening an issue

- Search existing issues first.
- Run `rw doctor` and include its output after removing anything private.
- Include the RepoWright version, operating system, shell, Python version, Git
  version, and GitHub CLI version when relevant.
- Use the bug or feature issue template.

## Development

```bash
python -m compileall -q src
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m repowright --help
```

No third-party package is required to run the test suite.

For an editable install:

```bash
uv venv
uv pip install -e .
```

## Pull requests

- Keep a pull request focused on one coherent improvement.
- Add or update tests for behavior changes.
- Update README or docs when user-facing behavior changes.
- Update CHANGELOG.md for notable user-facing changes.
- Run the full test suite before requesting review.
- Explain trade-offs and any remaining limitations.

## Compatibility

- Do not require Omarchy, DeveloperDocs, LazyGit, `fzf`, or `gum` for core
  discovery and Git behavior.
- Keep `rw path` machine-readable and limited to one path.
- Ask before adding hidden network calls, telemetry, or background processes.
- Preserve existing index and worktree state when an operation fails.

By participating, you agree to follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
