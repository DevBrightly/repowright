from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHELL_INSTALLER = ROOT / "install.sh"
POWERSHELL_INSTALLER = ROOT / "install.ps1"


class InstallScriptTests(unittest.TestCase):
    def skip_on_windows(self) -> None:
        if sys.platform == "win32":
            self.skipTest("install.sh refuses Windows; use install.ps1")

    def test_shell_installer_parses(self) -> None:
        shell = shutil.which("bash") or shutil.which("sh")
        if not shell:
            self.skipTest("no POSIX shell available")
        result = subprocess.run(
            [shell, "-n", str(SHELL_INSTALLER)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shell_installer_dry_run_shows_the_plan(self) -> None:
        self.skip_on_windows()
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("no POSIX shell available")
        result = subprocess.run(
            [shell, str(SHELL_INSTALLER), "--dry-run"],
            capture_output=True,
            text=True,
            env={**os.environ, "SHELL": "/bin/zsh"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("uv tool install", result.stdout)
        self.assertIn("rw doctor", result.stdout)
        self.assertIn('eval "$(rw shell-init zsh)"', result.stdout)

    def test_shell_installer_dry_run_survives_missing_shell(self) -> None:
        self.skip_on_windows()
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("no POSIX shell available")
        environment = {key: value for key, value in os.environ.items() if key != "SHELL"}
        result = subprocess.run(
            [shell, str(SHELL_INSTALLER), "--dry-run"],
            capture_output=True,
            text=True,
            env=environment,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shell_installer_rejects_unknown_options(self) -> None:
        self.skip_on_windows()
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("no POSIX shell available")
        result = subprocess.run(
            [shell, str(SHELL_INSTALLER), "--wat"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unknown option", result.stderr)

    def test_powershell_installer_parses(self) -> None:
        pwsh = shutil.which("pwsh")
        if not pwsh:
            self.skipTest("pwsh is not installed")
        command = (
            "$errors = $null; "
            "[System.Management.Automation.Language.Parser]::ParseFile("
            f"'{POWERSHELL_INSTALLER}', [ref]$null, [ref]$errors) | Out-Null; "
            "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_ }; exit 1 }"
        )
        result = subprocess.run(
            [pwsh, "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_powershell_installer_dry_run_mentions_the_directory_hint(self) -> None:
        if sys.platform != "win32":
            self.skipTest("install.ps1 targets Windows")
        pwsh = shutil.which("pwsh")
        if not pwsh:
            self.skipTest("pwsh is not installed")
        result = subprocess.run(
            [pwsh, "-NoProfile", "-File", str(POWERSHELL_INSTALLER), "-DryRun"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Set-Location (rw path PROJECT)", result.stdout)


if __name__ == "__main__":
    unittest.main()
