from __future__ import annotations

import io
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from repowright.display import render_project_list, supports_color
from repowright.models import GitSummary, Project


class DisplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clean = Project(
            "atlas",
            Path.home() / "Projects" / "devbrightly" / "atlas",
            "atlas",
            "git",
        )
        self.dirty = Project(
            "campaign",
            Path.home() / "Projects" / "devbrightly" / "campaign",
            "campaign",
            "git",
        )
        self.local = Project(
            "plugin",
            Path.home() / ".config" / "omarchy" / "plugins" / "example.plugin",
            "plugin",
            "git",
        )
        self.summaries = {
            self.clean.path: GitSummary(
                is_git=True,
                branch="main",
                has_head=True,
                has_upstream=True,
            ),
            self.dirty.path: GitSummary(
                is_git=True,
                branch="feat/filters",
                changed=4,
                ahead=2,
                behind=1,
                has_head=True,
                has_upstream=True,
            ),
            self.local.path: GitSummary(
                is_git=True,
                branch="main",
                changed=1,
                has_head=True,
            ),
        }

    def test_wide_output_has_semantic_state_and_paths(self) -> None:
        output = render_project_list(
            [self.clean, self.dirty, self.local],
            self.summaries,
            columns=130,
        )
        self.assertIn("✓ clean", output)
        self.assertIn("● 4 unsaved", output)
        self.assertIn("2 out · 1 in", output)
        self.assertIn("local only", output)
        self.assertIn("PATH", output)
        self.assertIn("~/Projects/devbrightly/campaign", output)
        self.assertIn("3 projects", output)
        self.assertIn("2 with unsaved changes", output)

    def test_narrow_output_omits_path_column(self) -> None:
        output = render_project_list(
            [self.clean, self.dirty, self.local],
            self.summaries,
            columns=80,
        )
        self.assertNotIn("PATH", output)
        self.assertNotIn(str(self.clean.path), output)

    def test_paths_can_be_forced_on_narrow_output(self) -> None:
        output = render_project_list(
            [self.clean],
            self.summaries,
            columns=80,
            show_paths=True,
        )
        self.assertIn("PATH", output)
        self.assertIn("atlas", output)

    def test_ansi_is_only_added_when_requested(self) -> None:
        plain = render_project_list([self.clean], self.summaries, columns=130)
        colored = render_project_list(
            [self.clean],
            self.summaries,
            columns=130,
            color=True,
        )
        self.assertNotIn("\033[", plain)
        self.assertIn("\033[", colored)

    def test_no_color_environment_disables_color(self) -> None:
        class TTY(io.StringIO):
            def isatty(self) -> bool:
                return True

        with patch.dict(os.environ, {"NO_COLOR": "1", "TERM": "xterm-256color"}):
            self.assertFalse(supports_color(stream=TTY()))


if __name__ == "__main__":
    unittest.main()
