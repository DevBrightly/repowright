from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from repowright.config import Config
from repowright.models import Project, RepowrightError
from repowright.release import bump_version, release_project


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )


class ReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.origin = self.root / "origin.git"
        self.project_path = self.root / "project"
        git(self.root, "init", "--bare", str(self.origin))
        git(self.root, "init", "-b", "main", str(self.project_path))
        git(self.project_path, "config", "user.name", "RepoWright Test")
        git(self.project_path, "config", "user.email", "test@example.com")
        (self.project_path / "package.json").write_text(
            json.dumps({"name": "demo", "version": "0.1.0"}, indent=2) + "\n"
        )
        (self.project_path / "manifest.json").write_text(
            json.dumps({"name": "demo", "version": "0.1.0"}, indent=2) + "\n"
        )
        (self.project_path / "CHANGELOG.md").write_text(
            "# Changelog\n\n"
            "All notable changes.\n\n"
            "## [Unreleased]\n\n"
            "### Added\n\n"
            "- A useful change.\n"
        )
        git(self.project_path, "add", ".")
        git(self.project_path, "commit", "-m", "Initial commit")
        git(self.project_path, "remote", "add", "origin", str(self.origin))
        git(self.project_path, "push", "-u", "origin", "main")
        git(self.origin, "symbolic-ref", "HEAD", "refs/heads/main")
        self.project = Project("demo", self.project_path, "demo", "git")
        self.config = Config(path=self.root / "config.toml", roots=(self.root,))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _version(self, name: str) -> str:
        return json.loads((self.project_path / name).read_text())["version"]

    def test_release_bumps_every_version_and_moves_the_changelog(self) -> None:
        release_project(
            self.project,
            self.config,
            "minor",
            yes=True,
            verify=False,
        )
        self.assertEqual(self._version("package.json"), "0.2.0")
        self.assertEqual(self._version("manifest.json"), "0.2.0")
        changelog = (self.project_path / "CHANGELOG.md").read_text()
        self.assertIn("## [Unreleased]", changelog)
        self.assertIn("## [0.2.0] - ", changelog)
        self.assertLess(changelog.index("## [Unreleased]"), changelog.index("## [0.2.0]"))
        self.assertLess(changelog.index("## [0.2.0]"), changelog.index("### Added"))
        log = git(self.project_path, "log", "-1", "--pretty=%s").stdout.strip()
        self.assertEqual(log, "chore: release v0.2.0")
        tags = git(self.project_path, "tag", "--list").stdout.splitlines()
        self.assertEqual(tags, ["v0.2.0"])
        self.assertEqual(git(self.project_path, "status", "--short").stdout.strip(), "")

    def test_release_push_updates_the_remote_and_tag(self) -> None:
        release_project(
            self.project,
            self.config,
            "patch",
            yes=True,
            verify=False,
            push=True,
        )
        remote_log = git(self.project_path, "log", "-1", "--pretty=%s", "origin/main").stdout
        self.assertEqual(remote_log.strip(), "chore: release v0.1.1")
        remote_tags = git(self.project_path, "ls-remote", "--tags", "origin").stdout
        self.assertIn("refs/tags/v0.1.1", remote_tags)

    def test_release_dry_run_changes_nothing(self) -> None:
        release_project(
            self.project,
            self.config,
            "major",
            yes=True,
            verify=False,
            dry_run=True,
        )
        self.assertEqual(self._version("package.json"), "0.1.0")
        self.assertEqual(git(self.project_path, "tag", "--list").stdout.strip(), "")

    def test_release_refuses_mismatched_version_files(self) -> None:
        manifest = self.project_path / "manifest.json"
        manifest.write_text(json.dumps({"name": "demo", "version": "9.9.9"}) + "\n")
        git(self.project_path, "add", "manifest.json")
        git(self.project_path, "commit", "-m", "Mismatch")
        with self.assertRaisesRegex(RepowrightError, "disagree"):
            release_project(self.project, self.config, "patch", yes=True, verify=False)

    def test_release_refuses_a_dirty_working_tree(self) -> None:
        (self.project_path / "notes.txt").write_text("unfinished\n")
        with self.assertRaisesRegex(RepowrightError, "working tree has changes"):
            release_project(self.project, self.config, "patch", yes=True, verify=False)

    def test_release_refuses_an_existing_tag(self) -> None:
        git(self.project_path, "tag", "v0.2.0")
        with self.assertRaisesRegex(RepowrightError, "already exists"):
            release_project(self.project, self.config, "minor", yes=True, verify=False)

    def test_bump_version_accepts_explicit_versions(self) -> None:
        self.assertEqual(bump_version("1.2.3", "patch"), "1.2.4")
        self.assertEqual(bump_version("1.2.3", "minor"), "1.3.0")
        self.assertEqual(bump_version("1.2.3", "major"), "2.0.0")
        self.assertEqual(bump_version("1.2.3", "4.5.6"), "4.5.6")


if __name__ == "__main__":
    unittest.main()
