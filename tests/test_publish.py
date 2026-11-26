from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from repowright.config import Config
from repowright.models import Project
from repowright.publish import _remote_url, sensitive_files


class PublishTests(unittest.TestCase):
    def test_remote_url_uses_configurable_ssh_alias(self) -> None:
        config = Config(
            path=Path("/tmp/config.toml"),
            roots=(),
            publish_ssh_alias="github-work",
        )
        self.assertEqual(
            _remote_url("octocat", "demo", config),
            "git@github-work:octocat/demo.git",
        )

    def test_default_remote_is_left_to_github_cli(self) -> None:
        config = Config(path=Path("/tmp/config.toml"), roots=())
        self.assertIsNone(_remote_url("octocat", "demo", config))

    def test_sensitive_file_detection_ignores_examples(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            (root / ".env").write_text("SECRET=1\n")
            (root / ".env.example").write_text("SECRET=\n")
            (root / "README.md").write_text("# Demo\n")
            project = Project("demo", root, "demo", "git")
            self.assertEqual(sensitive_files(project), [".env"])


if __name__ == "__main__":
    unittest.main()
