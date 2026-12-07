from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from repowright.models import GitSummary, Project


RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
CYAN = "\033[36m"


def supports_color(*, no_color: bool = False, stream: TextIO | None = None) -> bool:
    stream = stream or sys.stdout
    return (
        not no_color
        and "NO_COLOR" not in os.environ
        and os.environ.get("TERM") != "dumb"
        and stream.isatty()
    )


def paint(text: str, color: str, *, enabled: bool) -> str:
    return f"{color}{text}{RESET}" if enabled and text else text


def _fit(text: str, width: int, *, keep_end: bool = False) -> str:
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width == 1:
        return "…"
    return ("…" + text[-(width - 1):]) if keep_end else (text[:width - 1] + "…")


def _cell(
    text: str,
    width: int,
    *,
    color: str = "",
    enabled: bool = False,
    keep_end: bool = False,
) -> str:
    fitted = _fit(text, width, keep_end=keep_end)
    padding = " " * max(0, width - len(fitted))
    return paint(fitted + padding, color, enabled=enabled)


def _home_path(path: Path) -> str:
    try:
        relative = path.resolve().relative_to(Path.home().resolve())
    except ValueError:
        return str(path)
    return "~" if not relative.parts else "~/" + relative.as_posix()


def _shorten_path(path: Path, width: int) -> str:
    text = _home_path(path)
    if len(text) <= width:
        return text
    if width < 12:
        return _fit(text, width, keep_end=True)

    try:
        relative = path.resolve().relative_to(Path.home().resolve())
    except ValueError:
        return _fit(text, width, keep_end=True)
    parts = relative.parts
    anchors = (
        ("Projects", "~/Projects"),
        (".config", "~/.config/omarchy"),
    )
    prefix = ""
    for first, candidate in anchors:
        if parts and parts[0] == first:
            prefix = candidate
            break
    if prefix:
        compact = f"{prefix}/…/{path.name}"
        if len(compact) <= width:
            return compact
    suffix = f"…/{path.name}"
    if len(suffix) <= width:
        return suffix
    return _fit(text, width, keep_end=True)


@dataclass(frozen=True)
class _ListRow:
    project: Project
    summary: GitSummary


def _worktree(summary: GitSummary) -> tuple[str, str]:
    if not summary.is_git:
        return "○ no repo", RED
    if summary.changed:
        return f"● {summary.changed} unsaved", YELLOW
    return "✓ clean", GREEN


def _sync(summary: GitSummary) -> str:
    if not summary.is_git:
        return "—"
    if summary.ahead and summary.behind:
        return f"{summary.ahead} out · {summary.behind} in"
    if summary.ahead:
        return f"{summary.ahead} to send"
    if summary.behind:
        return f"{summary.behind} to get"
    return "—" if summary.has_upstream else "local only"


def render_summary(rows: list[_ListRow], *, color: bool) -> str:
    dirty = sum(row.summary.changed > 0 for row in rows)
    ahead = sum(row.summary.ahead > 0 for row in rows)
    behind = sum(row.summary.behind > 0 for row in rows)
    local = sum(row.summary.is_git and not row.summary.has_upstream for row in rows)
    no_git = sum(not row.summary.is_git for row in rows)
    parts = [f"{len(rows)} project{'s' if len(rows) != 1 else ''}"]
    if dirty:
        parts.append(paint(f"{dirty} with unsaved changes", YELLOW, enabled=color))
    if ahead:
        parts.append(paint(f"{ahead} ready to send", CYAN, enabled=color))
    if behind:
        parts.append(paint(f"{behind} with updates to get", CYAN, enabled=color))
    if local:
        parts.append(f"{local} not on GitHub")
    if no_git:
        parts.append(paint(f"{no_git} not a repo", RED, enabled=color))
    return " · ".join(parts)


def render_project_list(
    projects: list[Project],
    summaries: dict[Path, GitSummary],
    *,
    columns: int | None = None,
    color: bool = False,
    show_paths: bool = False,
) -> str:
    if not projects:
        return paint("No projects found.", DIM, enabled=color)

    terminal_columns = columns
    if terminal_columns is None:
        environment_columns = os.environ.get("COLUMNS", "")
        terminal_columns = (
            int(environment_columns)
            if environment_columns.isdigit()
            else shutil.get_terminal_size((120, 24)).columns
        )
    rows = [_ListRow(project, summaries[project.path]) for project in projects]
    if terminal_columns >= 112:
        project_cap, branch_cap, state_width, sync_width = 30, 24, 14, 14
    elif terminal_columns >= 90:
        project_cap, branch_cap, state_width, sync_width = 27, 21, 14, 14
    else:
        project_cap, branch_cap, state_width, sync_width = 24, 18, 13, 13
    project_width = min(project_cap, max(7, max(len(row.project.name) for row in rows)))
    branch_width = min(branch_cap, max(6, max(len(row.summary.branch) for row in rows)))
    gap = "   "
    show_path_column = show_paths or terminal_columns >= 112
    fixed_width = project_width + branch_width + state_width + sync_width + len(gap) * 4
    path_width = terminal_columns - fixed_width
    if path_width < 18 and not show_paths:
        show_path_column = False
    path_width = max(20, path_width)

    headers = [
        _cell("PROJECT", project_width, color=BOLD + CYAN, enabled=color),
        _cell("BRANCH", branch_width, color=BOLD + CYAN, enabled=color),
        _cell("CHANGES", state_width, color=BOLD + CYAN, enabled=color),
        _cell("SYNC", sync_width, color=BOLD + CYAN, enabled=color),
    ]
    if show_path_column:
        headers.append(_cell("PATH", path_width, color=BOLD + CYAN, enabled=color))

    lines = [gap.join(headers)]
    for row in rows:
        worktree, worktree_color = _worktree(row.summary)
        sync = _sync(row.summary)
        sync_color = YELLOW if sync == "local only" else CYAN
        cells = [
            _cell(row.project.name, project_width, color=BOLD, enabled=color),
            _cell(row.summary.branch, branch_width, color=DIM, enabled=color),
            _cell(worktree, state_width, color=worktree_color, enabled=color),
            _cell(sync, sync_width, color=sync_color, enabled=color),
        ]
        if show_path_column:
            path = _shorten_path(row.project.path, path_width)
            cells.append(_cell(path, path_width, color=DIM, enabled=color))
        lines.append(gap.join(cells))
    return "\n".join(lines) + "\n\n" + paint(
        render_summary(rows, color=color),
        DIM,
        enabled=color,
    )
