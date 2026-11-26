from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Project:
    name: str
    path: Path
    title: str
    kind: str


@dataclass(frozen=True)
class GitSummary:
    is_git: bool
    branch: str = "—"
    changed: int = 0
    ahead: int = 0
    behind: int = 0
    remote: str = ""
    has_head: bool = False
    has_upstream: bool = False


class RepowrightError(RuntimeError):
    """A user-facing RepoWright failure."""
