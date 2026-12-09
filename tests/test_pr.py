from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from repowright.models import Project, RepowrightError
from repowright.pr import create_pr, merge_pr, pr_status
from repowright.process import run as real_run

FAKE_GH = """#!/usr/bin/env python3
import json
import os
import sys

args = sys.argv[1:]
log_path = os.environ.get("FAKE_GH_LOG")
if log_path:
    with open(log_path, "a") as log:
        log.write(json.dumps(args) + "\\n")

state = {}
state_path = os.environ.get("FAKE_GH_STATE")
if state_path and os.path.exists(state_path):
    with open(state_path) as handle:
        state = json.load(handle)

if args[:2] == ["pr", "view"]:
    pr = state.get("pr")
    if pr is None:
        print('no pull requests found for branch "feature"', file=sys.stderr)
        sys.exit(1)
    print(json.dumps(pr))
    sys.exit(0)
if args[:2] == ["pr", "create"]:
    print("https://github.com/example/demo/pull/7")
    sys.exit(0)
if args[:2] == ["pr", "merge"]:
    sys.exit(0)
if args[:2] == ["repo", "view"]:
    print("main")
    sys.exit(0)
print("unexpected gh arguments: " + " ".join(args), file=sys.stderr)
sys.exit(2)
"""


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )


class PullRequestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.origin = self.root / "origin.git"
        self.project_path = self.root / "project"
        gh = self.root / "gh_fake.py"
        gh.write_text(FAKE_GH)
        self.state_path = self.root / "gh-state.json"
        self.log_path = self.root / "gh-log.jsonl"
        self.write_state({})

        git(self.root, "init", "--bare", str(self.origin))
        git(self.root, "init", "-b", "main", str(self.project_path))
        git(self.project_path, "config", "user.name", "RepoWright Test")
        git(self.project_path, "config", "user.email", "test@example.com")
        (self.project_path / "README.md").write_text("# Demo\n")
        git(self.project_path, "add", ".")
        git(self.project_path, "commit", "-m", "Initial commit")
        git(self.project_path, "remote", "add", "origin", str(self.origin))
        git(self.project_path, "push", "-u", "origin", "main")
        git(self.origin, "symbolic-ref", "HEAD", "refs/heads/main")

        git(self.project_path, "switch", "-c", "feature")
        (self.project_path / "feature.txt").write_text("feature work\n")
        git(self.project_path, "add", "feature.txt")
        git(self.project_path, "commit", "-m", "Add feature work")
        git(self.project_path, "push", "-u", "origin", "feature")

        self.project = Project("demo", self.project_path, "demo", "git")

        def route_gh(args: list[str], cwd: Path | None = None, **kwargs: object):
            name = Path(args[0]).name.lower() if args else ""
            if args and (args[0] == str(gh) or name in {"gh", "gh.exe", "gh.cmd"}):
                args = [sys.executable, str(gh), *args[1:]]
            return real_run(args, cwd=cwd, **kwargs)

        self.gh_patch = patch("repowright.pr.run", side_effect=route_gh)
        self.gh_patch.start()
        self.addCleanup(self.gh_patch.stop)
        self.gh_resolver = patch("repowright.pr._gh", return_value=str(gh))
        self.gh_resolver.start()
        self.addCleanup(self.gh_resolver.stop)
        self.environment = patch.dict(
            os.environ,
            {
                "FAKE_GH_STATE": str(self.state_path),
                "FAKE_GH_LOG": str(self.log_path),
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.addCleanup(self.temporary.cleanup)

    def write_state(self, state: dict[str, object]) -> None:
        self.state_path.write_text(json.dumps(state))

    def pr(self, **overrides: object) -> dict[str, object]:
        data: dict[str, object] = {
            "number": 7,
            "title": "Add feature work",
            "state": "OPEN",
            "isDraft": False,
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "reviewDecision": "APPROVED",
            "url": "https://github.com/example/demo/pull/7",
            "baseRefName": "main",
            "headRefName": "feature",
            "statusCheckRollup": [
                {"name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"}
            ],
        }
        data.update(overrides)
        return data

    def calls(self) -> list[list[str]]:
        if not self.log_path.exists():
            return []
        return [
            json.loads(line)
            for line in self.log_path.read_text().splitlines()
            if line.strip()
        ]

    def assert_no_call(self, *prefix: str) -> None:
        for call in self.calls():
            self.assertNotEqual(call[: len(prefix)], list(prefix))

    def test_create_pushes_the_branch_and_opens_a_pr(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            create_pr(self.project, yes=True)
        self.assertIn("Opened pull request", output.getvalue())
        create = next(call for call in self.calls() if call[:2] == ["pr", "create"])
        self.assertIn("--base", create)
        self.assertIn("main", create)
        self.assertIn("--head", create)
        self.assertIn("feature", create)
        self.assertIn("--title", create)
        upstream = git(
            self.project_path, "rev-parse", "--abbrev-ref", "@{upstream}"
        ).stdout.strip()
        self.assertEqual(upstream, "origin/feature")

    def test_create_uses_explicit_title_and_body(self) -> None:
        create_pr(self.project, title="Custom title", body="Custom body", yes=True)
        create = next(call for call in self.calls() if call[:2] == ["pr", "create"])
        self.assertIn("Custom title", create)
        self.assertIn("Custom body", create)

    def test_create_refuses_the_default_branch(self) -> None:
        git(self.project_path, "switch", "main")
        with self.assertRaisesRegex(RepowrightError, "default branch"):
            create_pr(self.project, yes=True)
        self.assert_no_call("pr", "create")

    def test_create_refuses_a_dirty_working_tree(self) -> None:
        (self.project_path / "unfinished.txt").write_text("draft\n")
        with self.assertRaisesRegex(RepowrightError, "unsaved changes"):
            create_pr(self.project, yes=True)
        self.assert_no_call("pr", "create")

    def test_create_reuses_an_existing_pull_request(self) -> None:
        self.write_state({"pr": self.pr()})
        output = io.StringIO()
        with redirect_stdout(output):
            create_pr(self.project, yes=True)
        self.assertIn("already exists", output.getvalue())
        self.assert_no_call("pr", "create")

    def test_create_dry_run_does_not_open_a_pr(self) -> None:
        create_pr(self.project, yes=True, dry_run=True)
        self.assert_no_call("pr", "create")

    def test_status_reports_checks_and_state(self) -> None:
        self.write_state(
            {
                "pr": self.pr(
                    statusCheckRollup=[
                        {"name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"},
                        {"name": "lint", "status": "IN_PROGRESS", "conclusion": ""},
                        {"name": "audit", "status": "COMPLETED", "conclusion": "FAILURE"},
                    ]
                )
            }
        )
        output = io.StringIO()
        with redirect_stdout(output):
            pr_status(self.project)
        text = output.getvalue()
        self.assertIn("PR #7", text)
        self.assertIn("1 passed", text)
        self.assertIn("1 pending", text)
        self.assertIn("1 failed", text)
        self.assertIn("audit", text)
        self.assertIn("APPROVED", text)

    def test_status_json_passes_through(self) -> None:
        self.write_state({"pr": self.pr()})
        output = io.StringIO()
        with redirect_stdout(output):
            pr_status(self.project, json_output=True)
        data = json.loads(output.getvalue())
        self.assertEqual(data["number"], 7)

    def test_merge_refuses_failed_checks(self) -> None:
        self.write_state(
            {
                "pr": self.pr(
                    statusCheckRollup=[
                        {"name": "tests", "status": "COMPLETED", "conclusion": "FAILURE"}
                    ]
                )
            }
        )
        with self.assertRaisesRegex(RepowrightError, "Checks failed"):
            merge_pr(self.project, yes=True)
        self.assert_no_call("pr", "merge")

    def test_merge_refuses_running_checks_without_wait(self) -> None:
        self.write_state(
            {
                "pr": self.pr(
                    statusCheckRollup=[
                        {"name": "tests", "status": "IN_PROGRESS", "conclusion": ""}
                    ]
                )
            }
        )
        with self.assertRaisesRegex(RepowrightError, "still running"):
            merge_pr(self.project, yes=True)
        self.assert_no_call("pr", "merge")

    def test_merge_squashes_and_returns_to_the_base_branch(self) -> None:
        self.write_state({"pr": self.pr()})
        merge_pr(self.project, yes=True)
        merge = next(call for call in self.calls() if call[:2] == ["pr", "merge"])
        self.assertIn("--squash", merge)
        self.assertIn("--delete-branch", merge)
        branch = git(self.project_path, "branch", "--show-current").stdout.strip()
        self.assertEqual(branch, "main")

    def test_merge_keeps_the_branch_when_requested(self) -> None:
        self.write_state({"pr": self.pr()})
        merge_pr(self.project, yes=True, delete_branch=False)
        merge = next(call for call in self.calls() if call[:2] == ["pr", "merge"])
        self.assertNotIn("--delete-branch", merge)

    def test_merge_dry_run_does_not_merge(self) -> None:
        self.write_state({"pr": self.pr()})
        merge_pr(self.project, yes=True, dry_run=True)
        self.assert_no_call("pr", "merge")
        branch = git(self.project_path, "branch", "--show-current").stdout.strip()
        self.assertEqual(branch, "feature")


if __name__ == "__main__":
    unittest.main()
