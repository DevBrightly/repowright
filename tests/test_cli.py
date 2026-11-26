from __future__ import annotations

import unittest

from repowright.cli import build_parser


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


if __name__ == "__main__":
    unittest.main()
