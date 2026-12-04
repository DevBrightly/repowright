from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from repowright.config import Config
from repowright.gitops import check_project
from repowright.models import Project, RepowrightError


class CheckTests(unittest.TestCase):
    def _project(self, root: Path) -> Project:
        return Project("demo", root, "demo", "local")

    def test_runs_configured_verification(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = Config(
                path=root / "config.toml",
                roots=(),
                verification_commands=('python -c "import sys; sys.exit(0)"',),
            )
            check_project(self._project(root), config)

    def test_raises_when_verification_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = Config(
                path=root / "config.toml",
                roots=(),
                verification_commands=('python -c "import sys; sys.exit(3)"',),
            )
            with self.assertRaisesRegex(RepowrightError, "Verification failed"):
                check_project(self._project(root), config)

    def test_missing_verification_is_informational(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = Config(path=root / "config.toml", roots=(), verification_commands=())
            check_project(self._project(root), config)


if __name__ == "__main__":
    unittest.main()
