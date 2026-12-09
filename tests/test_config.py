from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from repowright.config import default_config_path, load_config, write_starter_config
from repowright.models import RepowrightError


class ConfigTests(unittest.TestCase):
    def test_loads_roots_and_workflow_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            projects = root / "Projects"
            plugins = root / "Plugins"
            projects.mkdir()
            plugins.mkdir()
            config_path = root / "config.toml"
            config_path.write_text(
                f"""
[discovery]
roots = [{json.dumps(str(projects))}, {json.dumps(str(plugins))}]
max_depth = 2
follow_nested_repos = true

[verification]
enabled = true
commands = ["python -m unittest"]

[publish]
visibility = "public"
owner = "octocat"
protocol = "ssh"
ssh_alias = "github-work"
                """.strip()
            )
            with patch.dict(os.environ, {}, clear=False):
                for key in (
                    "REPOWRIGHT_ROOTS",
                    "PROJECT_ROOTS",
                    "REPOWRIGHT_GITHUB_OWNER",
                    "PROJECT_GITHUB_OWNER",
                ):
                    os.environ.pop(key, None)
                config = load_config(config_path)

        self.assertEqual(config.roots, (projects.resolve(), plugins.resolve()))
        self.assertEqual(config.max_depth, 2)
        self.assertTrue(config.follow_nested_repos)
        self.assertEqual(config.verification_commands, ("python -m unittest",))
        self.assertEqual(config.publish_visibility, "public")
        self.assertEqual(config.publish_owner, "octocat")
        self.assertEqual(config.publish_ssh_alias, "github-work")

    def test_environment_roots_override_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_path = root / "config.toml"
            config_path.write_text('[discovery]\nroots = ["~/ignored"]\n')
            with patch.dict(os.environ, {"REPOWRIGHT_ROOTS": f"{root}{os.pathsep}/tmp"}):
                config = load_config(config_path)
        self.assertEqual(config.roots[0], root.resolve())
        self.assertEqual(config.roots[1], Path("/tmp").resolve())

    def test_write_starter_config_does_not_overwrite_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "nested" / "config.toml"
            write_starter_config(path)
            path.write_text("[discovery]\nroots = [\"custom\"]\n")
            write_starter_config(path)
            self.assertIn("custom", path.read_text())

    def test_string_booleans_are_parsed_instead_of_truthy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            config_path = Path(temporary) / "config.toml"
            config_path.write_text('[verification]\nenabled = "false"\n')
            config = load_config(config_path)
        self.assertFalse(config.verification_enabled)

    def test_release_settings_are_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            config_path = Path(temporary) / "config.toml"
            config_path.write_text(
                '[release]\nversion_files = ["package.json", "manifest.json"]\n'
                'changelog = "NEWS.md"\ntag_prefix = ""\n'
            )
            config = load_config(config_path)
        self.assertEqual(
            config.release_version_files,
            ("package.json", "manifest.json"),
        )
        self.assertEqual(config.release_changelog, "NEWS.md")
        self.assertEqual(config.release_tag_prefix, "")

    def test_invalid_boolean_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            config_path = Path(temporary) / "config.toml"
            config_path.write_text('[verification]\nenabled = "sometimes"\n')
            with self.assertRaisesRegex(RepowrightError, "verification.enabled"):
                load_config(config_path)

    def test_invalid_depth_is_reported_without_a_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            config_path = Path(temporary) / "config.toml"
            config_path.write_text('[discovery]\nmax_depth = "deep"\n')
            with self.assertRaisesRegex(RepowrightError, "discovery.max_depth"):
                load_config(config_path)

    def test_default_path_follows_xdg_config_home(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with patch.dict(
                os.environ,
                {"XDG_CONFIG_HOME": temporary},
                clear=False,
            ):
                os.environ.pop("REPOWRIGHT_CONFIG", None)
                path = default_config_path()
        self.assertEqual(path, Path(temporary) / "repowright" / "config.toml")


if __name__ == "__main__":
    unittest.main()
