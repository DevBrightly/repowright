from __future__ import annotations

import subprocess
from pathlib import Path


def run(
    args: list[str],
    cwd: Path | None = None,
    *,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def run_live(
    args: list[str],
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, cwd=cwd, text=True, check=False)
    except OSError as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))
