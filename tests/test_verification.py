from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from repowright.config import Config
from repowright.gitops import verification_commands
from repowright.models import Project


class VerificationDetectionTests(unittest.TestCase):
    def _commands(self, root: Path) -> list[list[str]]:
        config = Config(path=root / "config.toml", roots=())
        return verification_commands(Project("demo", root, "demo", "local"), config)

    def test_detects_package_json_test_script(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "package.json").write_text(
                json.dumps({"scripts": {"test": "node --test"}})
            )
            (root / "pnpm-lock.yaml").write_text("")
            self.assertEqual(self._commands(root), [["pnpm", "test"]])

    def test_detects_python_unittest_project(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "pyproject.toml").write_text('[project]\nname = "demo"\n')
            (root / "tests").mkdir()
            self.assertEqual(
                self._commands(root),
                [["python", "-m", "unittest", "discover", "-s", "tests"]],
            )

    def test_detects_pytest_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "pyproject.toml").write_text(
                '[tool.pytest.ini_options]\naddopts = "-q"\n'
            )
            self.assertEqual(self._commands(root), [["python", "-m", "pytest"]])

    def test_detects_cargo_go_and_make(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Cargo.toml").write_text("[package]\nname = \"demo\"\n")
            self.assertEqual(self._commands(root), [["cargo", "test"]])

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "go.mod").write_text("module demo\n")
            self.assertEqual(self._commands(root), [["go", "test", "./..."]])

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Makefile").write_text(".PHONY: test\ntest:\n\tpython -m unittest\n")
            self.assertEqual(self._commands(root), [["make", "test"]])

    @unittest.skipIf(os.name == "nt", "shell scripts are not executable on Windows")
    def test_prefers_a_project_check_script(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "scripts" / "check.sh"
            script.parent.mkdir()
            script.write_text("#!/bin/sh\n")
            script.chmod(0o755)
            self.assertEqual(self._commands(root), [[str(script)]])


if __name__ == "__main__":
    unittest.main()
