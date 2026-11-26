from __future__ import annotations

import fnmatch
import re
import shutil
from pathlib import Path

from repowright.config import Config
from repowright.gitops import push_project, summary
from repowright.models import Project, RepowrightError
from repowright.process import run, run_live
from repowright.ui import confirm, prompt_text


SENSITIVE_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
    "secrets.*",
    ".npmrc",
    ".pypirc",
)
SAFE_ENV_SUFFIXES = {".example", ".sample", ".template"}
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


def _gh() -> str:
    gh = shutil.which("gh")
    if not gh:
        raise RepowrightError("GitHub CLI is required for publishing: https://cli.github.com/")
    return gh


def authenticated_owner(gh: str) -> str:
    result = run([gh, "api", "user", "--jq", ".login"])
    if result.returncode != 0 or not result.stdout.strip():
        raise RepowrightError(
            "Could not detect the authenticated GitHub account. "
            "Use --owner or set publish.owner in the RepoWright config."
        )
    return result.stdout.strip()


def sensitive_files(project: Project) -> list[str]:
    result = run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=project.path,
    )
    found: list[str] = []
    for name in result.stdout.splitlines():
        base = Path(name).name
        if any(base.endswith(suffix) for suffix in SAFE_ENV_SUFFIXES):
            continue
        if any(fnmatch.fnmatch(base, pattern) for pattern in SENSITIVE_PATTERNS):
            found.append(name)
    return found


def _initial_commit(
    project: Project,
    message: str,
    *,
    yes: bool,
) -> None:
    status = run(["git", "status", "--short"], cwd=project.path).stdout.strip()
    if not status:
        raise RepowrightError("The repository has no commit and no files to commit.")
    print("Initial commit:")
    print(status)
    if not yes and not confirm(f"Create initial commit {message!r}?", default=False):
        raise RepowrightError("Cancelled before the initial commit.")
    add = run(["git", "add", "--all"], cwd=project.path)
    if add.returncode != 0:
        raise RepowrightError(add.stderr.strip() or "Staging failed.")
    commit = run(["git", "commit", "-m", message], cwd=project.path, timeout=120)
    if commit.returncode != 0:
        raise RepowrightError(commit.stderr.strip() or "Initial commit failed.")
    print(commit.stdout.strip())


def _remote_url(
    owner: str,
    repo: str,
    config: Config,
) -> str | None:
    target = f"{owner}/{repo}"
    if config.publish_ssh_alias:
        return f"git@{config.publish_ssh_alias}:{target}.git"
    if config.publish_protocol == "ssh":
        return f"git@github.com:{target}.git"
    if config.publish_protocol == "https":
        return f"https://github.com/{target}.git"
    return None


def publish_project(
    project: Project,
    config: Config,
    *,
    owner: str | None = None,
    repo: str | None = None,
    visibility: str | None = None,
    description: str | None = None,
    message: str | None = None,
    push: bool = False,
    yes: bool = False,
    dry_run: bool = False,
    allow_sensitive: bool = False,
) -> None:
    if not (project.path / ".git").exists():
        if dry_run:
            print(f"Would initialize Git in {project.path}")
        elif yes or confirm("Initialize Git with branch 'main'?", default=False):
            result = run(["git", "init", "-b", "main"], cwd=project.path)
            if result.returncode != 0:
                raise RepowrightError(result.stderr.strip() or "Git initialization failed.")
        else:
            raise RepowrightError("Cancelled before initializing Git.")

    project_summary = summary(project)
    if project_summary.remote:
        raise RepowrightError(f"Origin already exists: {project_summary.remote}")

    repo_name = repo or project.name
    if not REPO_NAME.fullmatch(repo_name):
        raise RepowrightError(
            "Repository names may contain only letters, numbers, hyphens, underscores, or dots."
        )
    selected_visibility = (visibility or config.publish_visibility).lower()
    if selected_visibility not in {"private", "public"}:
        raise RepowrightError("Visibility must be 'private' or 'public'.")
    if description is None:
        description = project.title

    gh = _gh()
    selected_owner = owner or config.publish_owner or authenticated_owner(gh)
    target = f"{selected_owner}/{repo_name}"
    remote_url = _remote_url(selected_owner, repo_name, config)

    if not project_summary.has_head and not message and not dry_run:
        message = prompt_text("Initial commit message", default="Initial commit")
    initial_message = message or "Initial commit"

    if selected_visibility == "public":
        exposed = sensitive_files(project)
        if exposed and not allow_sensitive:
            names = "\n".join(f"  {name}" for name in exposed[:20])
            raise RepowrightError(
                "Refusing to publish a public repository with potentially sensitive files:\n"
                f"{names}\nRemove them or rerun with --allow-sensitive after reviewing them."
            )

    print("Publish plan:")
    print(f"  Local project: {project.path}")
    print(f"  GitHub repo:   {target}")
    print(f"  Visibility:    {selected_visibility.upper()}")
    if remote_url:
        print(f"  Git remote:    {remote_url}")
    else:
        print("  Git remote:    GitHub CLI default")
    if not project_summary.has_head:
        print(f"  Initial commit: {initial_message}")
    print(f"  Push now:      {'yes' if push else 'no'}")
    if not dry_run:
        default = selected_visibility == "private"
        if not yes and not confirm("Create this GitHub repository?", default=default):
            raise RepowrightError("Cancelled before repository creation.")
    if dry_run:
        print("Dry run: no repository, commit, remote, or push was created.")
        return

    if not summary(project).has_head:
        _initial_commit(project, initial_message, yes=True)

    command = [
        gh,
        "repo",
        "create",
        target,
        f"--{selected_visibility}",
        "--source",
        str(project.path),
        "--remote",
        "origin",
    ]
    if description:
        command.extend(["--description", description])
    result = run_live(command, cwd=project.path)
    if result.returncode != 0:
        raise RepowrightError("GitHub repository creation failed. Review the message above.")

    if remote_url:
        set_url = run(["git", "remote", "set-url", "origin", remote_url], cwd=project.path)
        if set_url.returncode != 0:
            raise RepowrightError(
                "The repository was created, but RepoWright could not set its remote URL. "
                "Inspect `git remote -v` and configure it manually."
            )
    print(f"Created {target}.")
    if push:
        push_project(project, yes=True)
    else:
        print(f"Not pushed. Later, run: rw push {project.name}")
