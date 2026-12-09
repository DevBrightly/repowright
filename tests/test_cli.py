from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from repowright.cli import build_parser, interactive, main


class ParserTests(unittest.TestCase):
    def test_publish_accepts_visibility_shortcuts(self) -> None:
        parser = build_parser()
        private = parser.parse_args(["publish", "demo", "--private"])
        public = parser.parse_args(["publish", "demo", "--public"])
        self.assertTrue(private.private)
        self.assertFalse(private.public)
        self.assertTrue(public.public)

    def test_ship_exposes_fast_and_safe_flags(self) -> None:
        args = build_parser().parse_args(
            ["ship", "demo", "-m", "Update", "--dry-run", "--no-verify"]
        )
        self.assertTrue(args.dry_run)
        self.assertTrue(args.no_verify)
        self.assertEqual(args.message, "Update")

    def test_list_exposes_human_display_controls(self) -> None:
        args = build_parser().parse_args(["list", "--paths", "--no-color"])
        self.assertTrue(args.paths)
        self.assertTrue(args.no_color)

    def test_release_parses_project_and_bump(self) -> None:
        args = build_parser().parse_args(["release", "demo", "minor", "--push"])
        self.assertEqual(args.items, ["demo", "minor"])
        self.assertTrue(args.push)

    def test_check_parses_a_project(self) -> None:
        args = build_parser().parse_args(["check", "demo"])
        self.assertEqual(args.name, "demo")

    def test_save_exposes_selective_staging(self) -> None:
        args = build_parser().parse_args(
            ["save", "demo", "--only", "README.md", "--only", "src/app.py", "--patch"]
        )
        self.assertEqual(args.only, ["README.md", "src/app.py"])
        self.assertTrue(args.patch)

    def test_pr_create_parses_options(self) -> None:
        args = build_parser().parse_args(
            ["pr", "create", "demo", "-t", "Title", "--draft", "--base", "main"]
        )
        self.assertEqual(args.pr_command, "create")
        self.assertEqual(args.name, "demo")
        self.assertEqual(args.title, "Title")
        self.assertTrue(args.draft)
        self.assertEqual(args.base, "main")

    def test_pr_status_exposes_json(self) -> None:
        args = build_parser().parse_args(["pr", "status", "demo", "--json"])
        self.assertEqual(args.pr_command, "status")
        self.assertTrue(args.json)

    def test_pr_merge_defaults_to_squash_and_waits_on_request(self) -> None:
        args = build_parser().parse_args(["pr", "merge", "demo", "--wait"])
        self.assertFalse(args.merge_commit)
        self.assertFalse(args.rebase)
        self.assertTrue(args.wait)
        rebase = build_parser().parse_args(["pr", "merge", "demo", "--rebase"])
        self.assertTrue(rebase.rebase)
        merge = build_parser().parse_args(["pr", "merge", "demo", "--merge"])
        self.assertTrue(merge.merge_commit)

    def test_everyday_help_hides_advanced_commands(self) -> None:
        help_text = build_parser().format_help()
        self.assertIn("save", help_text)
        self.assertIn("ship", help_text)
        self.assertIn("undo", help_text)
        self.assertNotIn("release", help_text)
        self.assertNotIn("publish", help_text)
        self.assertNotIn("completion", help_text)

    def test_help_command_parses_topics(self) -> None:
        args = build_parser().parse_args(["help", "release"])
        self.assertEqual(args.topics, ["release"])
        self.assertEqual(build_parser().parse_args(["help"]).topics, [])

    def test_undo_parses_a_project(self) -> None:
        args = build_parser().parse_args(["undo", "demo", "--yes"])
        self.assertEqual(args.name, "demo")
        self.assertTrue(args.yes)

    def test_without_a_terminal_rw_prints_the_start_guide(self) -> None:
        output = io.StringIO()
        with patch("repowright.cli.is_interactive", return_value=False):
            with redirect_stdout(output):
                interactive()
        self.assertIn("Start here", output.getvalue())
        self.assertIn("rw ship", output.getvalue())

    def test_cd_explains_that_it_needs_shell_integration(self) -> None:
        error = io.StringIO()
        with patch.dict("os.environ", {"SHELL": "/bin/zsh"}):
            with redirect_stderr(error):
                code = main(["cd", "demo"])
        self.assertEqual(code, 1)
        message = error.getvalue()
        self.assertIn("`rw cd` needs shell integration", message)
        self.assertIn('eval "$(rw shell-init zsh)"', message)
        self.assertIn("rw path PROJECT", message)

    def test_cd_suggests_powershell_on_windows(self) -> None:
        error = io.StringIO()
        with patch.dict("os.environ", {"SHELL": ""}):
            with patch("repowright.cli.os.name", "nt"):
                with redirect_stderr(error):
                    code = main(["cd", "demo"])
        self.assertEqual(code, 1)
        self.assertIn("Set-Location (rw path PROJECT)", error.getvalue())

    def test_init_prints_the_shell_integration_hint(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "config.toml"
            output = io.StringIO()
            with patch.dict("os.environ", {"SHELL": "/bin/zsh"}):
                with redirect_stdout(output):
                    code = main(["--config", str(config), "init"])
        self.assertEqual(code, 0)
        self.assertIn('eval "$(rw shell-init zsh)"', output.getvalue())


if __name__ == "__main__":
    unittest.main()
