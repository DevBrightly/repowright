from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path

from repowright.config import Config
from repowright.models import GitSummary, Project, RepowrightError
from repowright.process import run, run_live
from repowright.ui import confirm, is_interactive, prompt_text


def summary(project: Project) -> GitSummary:
    if not (project.path / ".git").exists():
        return GitSummary(is_git=False)

    branch = run(["git", "branch", "--show-current"], cwd=project.path).stdout.strip()
    status = run(["git", "status", "--porcelain"], cwd=project.path)
    remote = run(["git", "remote", "get-url", "origin"], cwd=project.path).stdout.strip()
    head = run(["git", "rev-parse", "--verify", "HEAD"], cwd=project.path)
    upstream = run(
        ["git", "rev-parse", "--abbrev-ref", "@{upstream}"],
        cwd=project.path,
    )
    ahead = behind = 0
    if upstream.returncode == 0:
        counts = run(
            ["git", "rev-list", "--left-right", "--count", "HEAD...@{upstream}"],
            cwd=project.path,
        ).stdout.split()
        if len(counts) == 2:
            try:
                ahead, behind = int(counts[0]), int(counts[1])
            except ValueError:
                pass

    return GitSummary(
        is_git=True,
        branch=branch or "detached",
        changed=len(status.stdout.splitlines()),
        ahead=ahead,
        behind=behind,
        remote=remote,
        has_head=head.returncode == 0,
        has_upstream=upstream.returncode == 0,
    )


def _package_command(project: Project) -> list[list[str]]:
    package = project.path / "package.json"
    if not package.is_file():
        return []
    try:
        scripts = json.loads(package.read_text()).get("scripts", {})
    except (OSError, ValueError, TypeError):
        return []
    if "test" not in scripts:
        return []
    if (project.path / "pnpm-lock.yaml").exists():
        return [["pnpm", "test"]]
    if (project.path / "yarn.lock").exists():
        return [["yarn", "test"]]
    if (project.path / "bun.lock").exists() or (project.path / "bun.lockb").exists():
        return [["bun", "test"]]
    return [["npm", "test"]]


def _detected_verification(project: Project) -> list[list[str]]:
    if os.name != "nt":
        script = project.path / "scripts" / "check.sh"
        if script.is_file() and os.access(script, os.X_OK):
            return [[str(script)]]

    package_commands = _package_command(project)
    if package_commands:
        return package_commands

    pyproject = project.path / "pyproject.toml"
    if pyproject.is_file():
        pytest_configured = (project.path / "pytest.ini").is_file()
        if not pytest_configured:
            try:
                data = tomllib.loads(pyproject.read_text())
            except (OSError, tomllib.TOMLDecodeError):
                data = {}
            tool = data.get("tool", {})
            pytest_configured = isinstance(tool, dict) and isinstance(
                tool.get("pytest"), dict
            )
        if pytest_configured:
            return [["python", "-m", "pytest"]]
        if (project.path / "tests").is_dir():
            return [["python", "-m", "unittest", "discover", "-s", "tests"]]

    if (project.path / "Cargo.toml").is_file():
        return [["cargo", "test"]]
    if (project.path / "go.mod").is_file():
        return [["go", "test", "./..."]]

    makefile = project.path / "Makefile"
    if makefile.is_file():
        try:
            text = makefile.read_text()
        except OSError:
            text = ""
        for target in ("check", "test"):
            if re.search(rf"(?m)^{target}\s*:", text):
                return [["make", target]]
    return []


def verification_commands(project: Project, config: Config) -> list[list[str]]:
    if not config.verification_enabled:
        return []
    if config.verification_commands:
        return [
            shlex.split(command, posix=True)
            for command in config.verification_commands
            if command.strip()
        ]
    return _detected_verification(project)


def _display_command(command: list[str]) -> str:
    return shlex.join(command)


def _verify(
    commands: list[list[str]],
    project: Project,
    *,
    failure_message: str = "Verification failed. Nothing was staged, committed, or pushed.",
) -> None:
    for command in commands:
        print(f"Verification: {_display_command(command)}")
        result = run_live(command, cwd=project.path)
        if result.returncode != 0:
            raise RepowrightError(failure_message)


def run_verification(
    project: Project,
    config: Config,
    *,
    failure_message: str = "Verification failed.",
) -> list[list[str]]:
    commands = verification_commands(project, config)
    if commands:
        _verify(commands, project, failure_message=failure_message)
    return commands


def check_project(project: Project, config: Config) -> None:
    if not config.verification_enabled:
        print("Verification is disabled in the configuration.")
        return
    commands = run_verification(project, config)
    if not commands:
        print("No verification command detected or configured.")
        return
    print("Verification passed.")


def _index_backup(project: Project) -> Path | None:
    result = run(["git", "rev-parse", "--git-path", "index"], cwd=project.path)
    if result.returncode != 0:
        return None
    index = Path(result.stdout.strip())
    if not index.is_absolute():
        index = (project.path / index).resolve()
    if not index.exists():
        return None
    backup_dir = Path(tempfile.mkdtemp(prefix="repowright-index-"))
    backup = backup_dir / "index"
    shutil.copy2(index, backup)
    return backup


def _restore_index(project: Project, backup: Path | None) -> None:
    if backup is None:
        # There was no index file before staging, so restore Git's empty index.
        run(["git", "read-tree", "--empty"], cwd=project.path)
        return
    result = run(["git", "rev-parse", "--git-path", "index"], cwd=project.path)
    if result.returncode != 0:
        return
    index = Path(result.stdout.strip())
    if not index.is_absolute():
        index = (project.path / index).resolve()
    shutil.copy2(backup, index)
    shutil.rmtree(backup.parent, ignore_errors=True)


def _discard_index_backup(backup: Path | None) -> None:
    if backup is not None:
        shutil.rmtree(backup.parent, ignore_errors=True)


def _status_lines(project: Project) -> list[str]:
    return run(["git", "status", "--short"], cwd=project.path).stdout.splitlines()


def _diff_stat(project: Project) -> str:
    result = run(["git", "diff", "--stat", "HEAD"], cwd=project.path)
    if result.returncode != 0:
        result = run(["git", "diff", "--stat"], cwd=project.path)
    return result.stdout.strip()


def _stage_label(paths: Sequence[str] | None, patch: bool) -> str | None:
    if patch and paths:
        return f"selected hunks in {', '.join(paths)}"
    if patch:
        return "selected hunks"
    if paths:
        return ", ".join(paths)
    return None


def _print_preview(
    project: Project,
    project_summary: GitSummary,
    message: str | None,
    verify_commands: list[list[str]],
    *,
    will_push: bool,
    stage_label: str | None = None,
) -> None:
    print(f"{project.title} · {project_summary.branch}")
    status_lines = _status_lines(project) if project_summary.changed else []
    if status_lines:
        print(f"{len(status_lines)} changed file(s)")
        for line in status_lines[:20]:
            print(f"  {line}")
        if len(status_lines) > 20:
            print(f"  … and {len(status_lines) - 20} more")
        diff_stat = _diff_stat(project)
        if diff_stat:
            print("\n" + diff_stat)
        print()
    else:
        print("Working tree: clean")
    if message:
        print(f"Commit: {message}")
    if stage_label:
        print(f"Stage: {stage_label}")
    if verify_commands:
        print("Verification: " + ", ".join(_display_command(item) for item in verify_commands))
    if will_push:
        print(f"Push: {project_summary.branch} → {project_summary.remote}")
    print()


def _stage(
    project: Project,
    paths: Sequence[str] | None,
    patch: bool,
) -> subprocess.CompletedProcess[str]:
    if patch:
        command = ["git", "add", "--patch"]
        if paths:
            command.extend(["--", *paths])
        return run_live(command, cwd=project.path)
    command = ["git", "add", "--", *paths] if paths else ["git", "add", "--all"]
    return run(command, cwd=project.path)


def _prepare_commit(
    project: Project,
    config: Config,
    message: str,
    verify: bool,
    *,
    paths: Sequence[str] | None = None,
    patch: bool = False,
) -> None:
    commands = verification_commands(project, config) if verify else []
    _verify(commands, project)
    backup = _index_backup(project)
    add = _stage(project, paths, patch)
    if add.returncode != 0:
        repowright_error = RepowrightError(add.stderr.strip() or "Staging failed.")
        _restore_index(project, backup)
        raise repowright_error
    staged = run(["git", "diff", "--cached", "--name-only"], cwd=project.path).stdout.strip()
    if not staged:
        _restore_index(project, backup)
        raise RepowrightError("Nothing changed after staging.")
    commit = run(["git", "commit", "-m", message], cwd=project.path, timeout=120)
    if commit.returncode != 0:
        _restore_index(project, backup)
        raise RepowrightError(commit.stderr.strip() or commit.stdout.strip() or "Commit failed.")
    _discard_index_backup(backup)
    print(commit.stdout.strip())


def save_project(
    project: Project,
    config: Config,
    *,
    message: str | None,
    yes: bool = False,
    verify: bool = True,
    dry_run: bool = False,
    paths: Sequence[str] | None = None,
    patch: bool = False,
) -> None:
    project_summary = summary(project)
    if not project_summary.is_git:
        raise RepowrightError(
            f"{project.title} is not a Git repository. Use `rw publish` when it is ready."
        )
    if patch and not is_interactive():
        raise RepowrightError("--patch requires an interactive terminal.")
    if not project_summary.changed:
        print(f"{project.title} is clean; nothing to save.")
        return
    if not message and not dry_run:
        message = prompt_text("Commit message")
    if not message:
        raise RepowrightError("A commit message is required. Use -m/--message.")
    verify_commands = verification_commands(project, config) if verify else []
    _print_preview(
        project,
        project_summary,
        message,
        verify_commands,
        will_push=False,
        stage_label=_stage_label(paths, patch),
    )
    if dry_run:
        return
    if not yes and not confirm("Save this commit locally?", default=False):
        raise RepowrightError("Cancelled before saving.")
    _prepare_commit(project, config, message, verify, paths=paths, patch=patch)
    print("Saved locally. Nothing was pushed.")


def _push(project: Project, project_summary: GitSummary, *, yes: bool) -> None:
    if not project_summary.remote:
        raise RepowrightError("No origin is configured. Use `rw publish` first.")
    if project_summary.branch == "detached":
        raise RepowrightError("Cannot push from a detached HEAD.")
    if not yes and not confirm(
        f"Push {project_summary.branch} to origin?",
        default=False,
    ):
        raise RepowrightError("Cancelled before push.")
    command = ["git", "push"]
    if not project_summary.has_upstream:
        command = ["git", "push", "-u", "origin", project_summary.branch]
    result = run_live(command, cwd=project.path)
    if result.returncode != 0:
        raise RepowrightError("Push failed. Any new commit remains safely on this machine.")


def push_project(
    project: Project,
    *,
    yes: bool = False,
) -> None:
    project_summary = summary(project)
    if not project_summary.is_git:
        raise RepowrightError(f"{project.title} is not a Git repository.")
    if not project_summary.has_head:
        raise RepowrightError("There is no commit to push yet.")
    if project_summary.has_upstream and project_summary.ahead == 0:
        print(f"{project.title} has no local commits waiting to push.")
        if project_summary.changed:
            print(f"{project_summary.changed} uncommitted change(s) were not included.")
        return
    if project_summary.changed:
        print(
            f"Warning: {project_summary.changed} working-tree change(s) "
            "will not be included in this push."
        )
    _push(project, project_summary, yes=yes)
    print(f"Pushed {project_summary.branch}.")


def ship_project(
    project: Project,
    config: Config,
    *,
    message: str | None,
    yes: bool = False,
    verify: bool = True,
    dry_run: bool = False,
    paths: Sequence[str] | None = None,
    patch: bool = False,
) -> None:
    project_summary = summary(project)
    if not project_summary.is_git:
        raise RepowrightError(
            f"{project.title} is not a Git repository. Use `rw publish` when it is ready."
        )
    if not project_summary.remote:
        raise RepowrightError("No origin is configured. Use `rw publish` first.")
    if patch and not is_interactive():
        raise RepowrightError("--patch requires an interactive terminal.")
    needs_push = not project_summary.has_upstream or project_summary.ahead > 0
    if not project_summary.changed and not needs_push:
        print(f"{project.title} is already shipped. Nothing to do.")
        return
    if project_summary.changed and not message and not dry_run:
        message = prompt_text("Commit message")
    if project_summary.changed and not message:
        message = "(commit message required)"
    verify_commands = (
        verification_commands(project, config)
        if project_summary.changed and verify
        else []
    )
    _print_preview(
        project,
        project_summary,
        message if project_summary.changed else None,
        verify_commands,
        will_push=True,
        stage_label=_stage_label(paths, patch) if project_summary.changed else None,
    )
    if dry_run:
        print("Dry run: no files were staged, no commit was created, and nothing was pushed.")
        return
    if not yes and not confirm("Ship this project?", default=False):
        raise RepowrightError("Cancelled before shipping.")

    if project_summary.changed:
        assert message is not None
        _prepare_commit(project, config, message, verify, paths=paths, patch=patch)
    refreshed = summary(project)
    _push(project, refreshed, yes=True)
    print(f"Shipped {project.title}.")
