from __future__ import annotations

import json
import shutil
import time
from typing import Any

from repowright.gitops import summary
from repowright.models import GitSummary, Project, RepowrightError
from repowright.process import run, run_live
from repowright.ui import confirm

CHECKS_FIELDS = (
    "number,title,state,isDraft,mergeable,mergeStateStatus,reviewDecision,"
    "url,baseRefName,headRefName,statusCheckRollup"
)
PASSING_STATES = {"SUCCESS", "NEUTRAL", "SKIPPED"}
FAILING_STATES = {
    "FAILURE",
    "ERROR",
    "CANCELLED",
    "TIMED_OUT",
    "ACTION_REQUIRED",
    "STARTUP_FAILURE",
}
PENDING_STATES = {"PENDING", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED", "EXPECTED"}
MERGE_STRATEGIES = {"squash", "merge", "rebase"}


def _gh() -> str:
    gh = shutil.which("gh")
    if not gh:
        raise RepowrightError(
            "GitHub CLI is required for pull requests: https://cli.github.com/"
        )
    return gh


def default_branch(project: Project) -> str:
    remote = run(
        ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
        cwd=project.path,
    )
    if remote.returncode == 0 and remote.stdout.strip():
        return remote.stdout.strip().split("/", 1)[-1]

    gh = shutil.which("gh")
    if gh:
        result = run(
            [
                gh,
                "repo",
                "view",
                "--json",
                "defaultBranchRef",
                "--jq",
                ".defaultBranchRef.name",
            ],
            cwd=project.path,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()

    for candidate in ("main", "master"):
        exists = run(
            ["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{candidate}"],
            cwd=project.path,
        )
        if exists.returncode == 0:
            return candidate
    return ""


def _require_repository(project: Project) -> GitSummary:
    project_summary = summary(project)
    if not project_summary.is_git:
        raise RepowrightError(f"{project.title} is not a Git repository.")
    if not project_summary.has_head:
        raise RepowrightError("There is no commit to work with yet.")
    if project_summary.branch == "detached":
        raise RepowrightError("Cannot work with a pull request from a detached HEAD.")
    if not project_summary.remote:
        raise RepowrightError("No origin is configured. Use `rw publish` first.")
    return project_summary


def _view(project: Project, gh: str) -> dict[str, Any] | None:
    result = run(
        [gh, "pr", "view", "--json", CHECKS_FIELDS],
        cwd=project.path,
        timeout=60,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        if "no pull requests found" in message.lower():
            return None
        raise RepowrightError(message or "Could not read the pull request.")
    try:
        data = json.loads(result.stdout)
    except ValueError as exc:
        raise RepowrightError("GitHub returned unreadable pull request data.") from exc
    if not isinstance(data, dict):
        raise RepowrightError("GitHub returned unreadable pull request data.")
    return data


def _commit_subject(project: Project) -> str:
    result = run(["git", "log", "-1", "--pretty=%s"], cwd=project.path)
    return result.stdout.strip() or "Update project"


def _commit_body(project: Project) -> str:
    return run(["git", "log", "-1", "--pretty=%b"], cwd=project.path).stdout.strip()


def _refuse_default_branch(project_summary: GitSummary, base: str) -> None:
    if base and project_summary.branch == base:
        raise RepowrightError(
            f"Refusing to open a pull request from the default branch {base}. "
            "Create a branch first."
        )


def create_pr(
    project: Project,
    *,
    title: str | None = None,
    body: str | None = None,
    base: str | None = None,
    draft: bool = False,
    yes: bool = False,
    dry_run: bool = False,
) -> None:
    project_summary = _require_repository(project)
    gh = _gh()
    base = base or default_branch(project)
    _refuse_default_branch(project_summary, base)
    if project_summary.changed:
        raise RepowrightError(
            "There are unsaved changes. Save or ship them before opening a pull request."
        )

    existing = _view(project, gh)
    if existing:
        print(
            f"Pull request #{existing.get('number')} already exists: "
            f"{existing.get('url')}"
        )
        return

    title = title or _commit_subject(project)
    body = body if body is not None else _commit_body(project)

    print(f"{project.title} · {project_summary.branch}")
    if base:
        print(f"Base: {base} ← {project_summary.branch}")
    print(f"Title: {title}")
    if body:
        print(f"Body: {body.splitlines()[0]}")
    print(f"Push: {'yes' if not dry_run else 'skipped (dry run)'}")
    print(f"Draft: {'yes' if draft else 'no'}")
    print()

    if dry_run:
        print("Dry run: the branch was not pushed and no pull request was created.")
        return
    if not yes and not confirm(
        f"Open a pull request for {project_summary.branch}?",
        default=False,
    ):
        raise RepowrightError("Cancelled before opening the pull request.")

    push = ["git", "push"]
    if not project_summary.has_upstream:
        push = ["git", "push", "-u", "origin", project_summary.branch]
    pushed = run_live(push, cwd=project.path)
    if pushed.returncode != 0:
        raise RepowrightError("Push failed. No pull request was created.")

    command = [gh, "pr", "create", "--title", title, "--body", body]
    if base:
        command.extend(["--base", base])
    command.extend(["--head", project_summary.branch])
    if draft:
        command.append("--draft")
    result = run(command, cwd=project.path, timeout=120)
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise RepowrightError(
            f"The branch was pushed, but the pull request was not created. {message}"
        )
    url = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    print(f"Opened pull request{': ' + url if url else '.'}")


def _check_counts(data: dict[str, Any]) -> tuple[int, int, int, list[str]]:
    rollup = data.get("statusCheckRollup") or []
    passed = pending = failed = 0
    failing: list[str] = []
    for item in rollup:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("context") or "check")
        status = str(item.get("status") or "").upper()
        conclusion = str(item.get("conclusion") or item.get("state") or "").upper()
        if status and status != "COMPLETED":
            pending += 1
        elif conclusion in PASSING_STATES:
            passed += 1
        elif conclusion in FAILING_STATES:
            failed += 1
            failing.append(name)
        elif conclusion in PENDING_STATES:
            pending += 1
        else:
            pending += 1
    return passed, pending, failed, failing


def _checks_line(data: dict[str, Any]) -> str:
    if not (data.get("statusCheckRollup") or []):
        return "Checks: none reported"
    passed, pending, failed, failing = _check_counts(data)
    parts = [f"{passed} passed", f"{pending} pending", f"{failed} failed"]
    line = "Checks: " + ", ".join(parts)
    if failing:
        line += f" ({', '.join(failing)})"
    return line


def pr_status(project: Project, *, json_output: bool = False) -> None:
    _require_repository(project)
    gh = _gh()
    data = _view(project, gh)
    if data is None:
        print(f"No pull request for {summary(project).branch}.")
        return
    if json_output:
        print(json.dumps(data, indent=2))
        return

    state = str(data.get("state") or "UNKNOWN")
    if data.get("isDraft"):
        state += " · draft"
    merge = data.get("mergeStateStatus") or data.get("mergeable") or "unknown"
    review = data.get("reviewDecision") or "no review decision"
    print(f"PR #{data.get('number')} · {data.get('title')}")
    print(str(data.get("url") or ""))
    print(f"State: {state} · Merge: {merge} · Review: {review}")
    print(f"Branch: {data.get('baseRefName')} ← {data.get('headRefName')}")
    print(_checks_line(data))


def _poll_checks(
    project: Project,
    gh: str,
    *,
    wait: bool,
    timeout: int,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    data = _view(project, gh)
    if data is None:
        raise RepowrightError("No pull request found for the current branch.")
    while True:
        _, pending, failed, failing = _check_counts(data)
        if failed:
            raise RepowrightError(
                "Checks failed: " + ", ".join(failing) + ". Fix them before merging."
            )
        if pending == 0:
            return data
        if not wait:
            raise RepowrightError(
                f"{pending} check(s) are still running. Re-run with --wait to wait for them."
            )
        if time.monotonic() >= deadline:
            raise RepowrightError(
                f"Checks were still running after {timeout} seconds. Nothing was merged."
            )
        print(f"Waiting for {pending} check(s)…")
        time.sleep(10)
        refreshed = _view(project, gh)
        if refreshed is None:
            raise RepowrightError("The pull request is no longer available.")
        data = refreshed


def merge_pr(
    project: Project,
    *,
    strategy: str = "squash",
    delete_branch: bool = True,
    wait: bool = False,
    timeout: int = 900,
    yes: bool = False,
    dry_run: bool = False,
) -> None:
    if strategy not in MERGE_STRATEGIES:
        raise RepowrightError("Merge strategy must be squash, merge, or rebase.")
    project_summary = _require_repository(project)
    gh = _gh()
    base = default_branch(project)
    _refuse_default_branch(project_summary, base)
    if project_summary.changed:
        raise RepowrightError(
            "There are unsaved changes. Save or discard them before merging."
        )

    data = _poll_checks(project, gh, wait=wait, timeout=timeout)
    number = data.get("number")
    state = str(data.get("state") or "").upper()
    if state != "OPEN":
        raise RepowrightError(f"Pull request #{number} is {state.lower() or 'not open'}.")
    if data.get("isDraft"):
        raise RepowrightError("The pull request is still a draft. Mark it ready first.")
    if str(data.get("mergeable") or "").upper() == "CONFLICTING":
        raise RepowrightError("The pull request has conflicts. Resolve them before merging.")
    if str(data.get("mergeStateStatus") or "").upper() == "DIRTY":
        raise RepowrightError("GitHub reports the pull request as dirty or conflicted.")

    print(f"PR #{number} · {data.get('title')}")
    print(f"Merge: {strategy}")
    print(_checks_line(data))
    print(f"Delete branch: {'yes' if delete_branch else 'no'}")
    print()

    if dry_run:
        print("Dry run: nothing was merged.")
        return
    if not yes and not confirm(f"Merge pull request #{number} with {strategy}?", default=False):
        raise RepowrightError("Cancelled before merging.")

    command = [gh, "pr", "merge", str(number), f"--{strategy}"]
    if delete_branch:
        command.append("--delete-branch")
    merged = run(command, cwd=project.path, timeout=180)
    if merged.returncode != 0:
        message = (merged.stderr or merged.stdout).strip()
        raise RepowrightError(message or "The pull request could not be merged.")
    if merged.stdout.strip():
        print(merged.stdout.strip())

    _return_to_base(project, base)
    print(f"Merged pull request #{number} ({strategy}).")


def _return_to_base(project: Project, base: str) -> None:
    if not base:
        return
    fetched = run(["git", "fetch", "origin"], cwd=project.path)
    if fetched.returncode != 0:
        print("Merged, but fetching origin failed. Check your connection and run `git fetch origin`.")
        return
    current = run(["git", "branch", "--show-current"], cwd=project.path).stdout.strip()
    if current != base:
        switched = run(["git", "switch", base], cwd=project.path)
        if switched.returncode != 0:
            switched = run(
                ["git", "switch", "-c", base, "--track", f"origin/{base}"],
                cwd=project.path,
            )
        if switched.returncode != 0:
            print(f"Merged, but could not switch to {base}: {switched.stderr.strip()}")
            return
    pulled = run(["git", "pull", "--ff-only"], cwd=project.path)
    if pulled.returncode != 0:
        print(f"Merged, but {base} could not fast-forward. Run `git pull --ff-only`.")
