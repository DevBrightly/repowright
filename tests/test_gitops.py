from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from repowright.config import Config
from repowright.gitops import save_project, ship_project, summary, undo_last_commit
from repowright.models import RepowrightError


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )


class GitShipTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.origin = self.root / "origin.git"
        self.project = self.root / "project"
        git(self.root, "init", "--bare", str(self.origin))
        git(self.root, "init", "-b", "main", str(self.project))
        git(self.project, "config", "user.name", "RepoWright Test")
        git(self.project, "config", "user.email", "test@example.com")
        (self.project / "README.md").write_text("# Test\n")
        git(self.project, "add", "README.md")
        git(self.project, "commit", "-m", "Initial commit")
        git(self.project, "remote", "add", "origin", str(self.origin))
        git(self.project, "push", "-u", "origin", "main")
        self.config = Config(path=self.root / "config.toml", roots=(self.root,))
        self.repowright_project = __import__(
            "repowright.models",
            fromlist=["Project"],
        ).Project("project", self.project, "project", "git")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_ship_commits_and_pushes_once(self) -> None:
        (self.project / "README.md").write_text("# Test\nUpdated\n")
        ship_project(
            self.repowright_project,
            self.config,
            message="Update README",
            yes=True,
            verify=False,
        )
        self.assertEqual(summary(self.repowright_project).changed, 0)
        remote_log = git(self.project, "log", "-1", "--pretty=%s", "origin/main").stdout.strip()
        self.assertEqual(remote_log, "Update README")

    def test_ship_uses_one_confirmation(self) -> None:
        (self.project / "README.md").write_text("# Test\nOne gate\n")
        with patch("repowright.gitops.confirm", return_value=True) as confirm:
            ship_project(
                self.repowright_project,
                self.config,
                message="One gate",
                verify=False,
            )
        confirm.assert_called_once_with(
            "Save these changes and send them to GitHub?", default=False
        )

    def test_cancelled_ship_does_not_stage_or_commit(self) -> None:
        (self.project / "README.md").write_text("# Test\nNot shipped\n")
        with patch("repowright.gitops.confirm", return_value=False):
            with self.assertRaisesRegex(RepowrightError, "Cancelled"):
                ship_project(
                    self.repowright_project,
                    self.config,
                    message="Should not commit",
                )
        staged = git(self.project, "diff", "--cached", "--name-only").stdout.strip()
        self.assertEqual(staged, "")
        self.assertEqual(summary(self.repowright_project).ahead, 0)

    def test_existing_staged_state_is_preserved_when_cancelled(self) -> None:
        (self.project / "README.md").write_text("# Test\nStaged\n")
        (self.project / "other.txt").write_text("other\n")
        git(self.project, "add", "README.md")
        with patch("repowright.gitops.confirm", return_value=False):
            with self.assertRaisesRegex(RepowrightError, "Cancelled"):
                ship_project(
                    self.repowright_project,
                    self.config,
                    message="Should not commit",
                )
        staged = git(self.project, "diff", "--cached", "--name-only").stdout.strip()
        self.assertEqual(staged, "README.md")

    def test_save_can_stage_only_selected_paths(self) -> None:
        (self.project / "README.md").write_text("# Test\nSelected\n")
        (self.project / "other.txt").write_text("other\n")
        save_project(
            self.repowright_project,
            self.config,
            message="Only the README",
            yes=True,
            verify=False,
            paths=["README.md"],
        )
        committed = git(
            self.project,
            "show",
            "--name-only",
            "--pretty=format:",
            "HEAD",
        ).stdout.splitlines()
        self.assertEqual(committed, ["README.md"])
        status = git(self.project, "status", "--short").stdout
        self.assertIn("?? other.txt", status)

    def test_undo_keeps_changes_staged(self) -> None:
        (self.project / "README.md").write_text("# Test\nUndo me\n")
        git(self.project, "add", "README.md")
        git(self.project, "commit", "-m", "Temporary save")
        undo_last_commit(self.repowright_project, yes=True)
        head = git(self.project, "log", "-1", "--pretty=%s").stdout.strip()
        staged = git(self.project, "diff", "--cached", "--name-only").stdout.splitlines()
        self.assertEqual(head, "Initial commit")
        self.assertEqual(staged, ["README.md"])

    def test_undo_refuses_a_save_that_was_already_sent(self) -> None:
        (self.project / "README.md").write_text("# Test\nAlready sent\n")
        git(self.project, "add", "README.md")
        git(self.project, "commit", "-m", "Sent save")
        git(self.project, "push")
        with self.assertRaisesRegex(RepowrightError, "already sent"):
            undo_last_commit(self.repowright_project, yes=True)

    def test_undo_refuses_the_first_save(self) -> None:
        git(self.project, "branch", "--unset-upstream")
        with self.assertRaisesRegex(RepowrightError, "first save"):
            undo_last_commit(self.repowright_project, yes=True)


if __name__ == "__main__":
    unittest.main()
