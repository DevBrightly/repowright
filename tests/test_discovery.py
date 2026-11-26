from __future__ import annotations

import subprocess
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from repowright.config import Config
from repowright.discovery import current_project, discover, rank_projects, resolve_project
from repowright.models import Project, RepowrightError


def _config(root: Path, *, follow_nested: bool = False) -> Config:
    return Config(
        path=root / "config.toml",
        roots=(root,),
        max_depth=4,
        follow_nested_repos=follow_nested,
    )


class DiscoveryTests(unittest.TestCase):
    def test_discovers_manifests_and_skips_dependency_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "alpha").mkdir()
            (root / "alpha" / "package.json").write_text("{}")
            (root / "beta").mkdir()
            (root / "beta" / ".git").mkdir()
            (root / "beta" / "nested" / "package.json").parent.mkdir(parents=True)
            (root / "beta" / "nested" / "package.json").write_text("{}")
            (root / "node_modules" / "ignored").mkdir(parents=True)
            (root / "node_modules" / "ignored" / "package.json").write_text("{}")
            projects = discover(_config(root))
        self.assertEqual({project.name for project in projects}, {"alpha", "beta"})

    def test_manifest_uses_slugged_friendly_name(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plugin = root / "io.example.plugin"
            plugin.mkdir()
            (plugin / "manifest.json").write_text('{"name": "Better Battery"}')
            projects = discover(_config(root))
        self.assertEqual(projects[0].name, "better-battery")
        self.assertEqual(projects[0].title, "Better Battery")

    def test_ranking_prefers_prefix_over_incidental_substring(self) -> None:
        projects = [
            Project("brightug", Path("/work/brightug"), "brightug", "git"),
            Project(
                "yt-music",
                Path("/work/devbrightly.ytmusic"),
                "yt-music",
                "local",
            ),
        ]
        ranked = rank_projects("bright", projects)
        self.assertEqual(ranked[0].project.name, "brightug")

    def test_equal_strong_matches_fail_cleanly_without_tty(self) -> None:
        projects = [
            Project("nottiesduel", Path("/work/nottiesduel"), "nottiesduel", "git"),
            Project(
                "nottiesduel-edgegap",
                Path("/work/nottiesduel-edgegap"),
                "nottiesduel-edgegap",
                "git",
            ),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "config.toml").write_text("")
            config = Config(path=root / "config.toml", roots=(root,))
            with patch("repowright.discovery.discover", return_value=projects):
                with self.assertRaisesRegex(RepowrightError, "Ambiguous project name"):
                    resolve_project("duel", config)

    def test_current_project_can_be_outside_configured_roots(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "outside" / "repo"
            project.mkdir(parents=True)
            subprocess.run(
                ["git", "init", "-b", "main"],
                cwd=project,
                check=True,
                capture_output=True,
            )
            config = Config(path=root / "config.toml", roots=())
            with chdir(project):
                selected = current_project(config)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.path, project.resolve())


if __name__ == "__main__":
    unittest.main()
