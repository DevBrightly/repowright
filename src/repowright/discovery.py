from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from repowright.config import Config
from repowright.models import Project, RepowrightError
from repowright.process import run
from repowright.ui import choose, is_interactive


SKIP_DIRS = {
    ".cache",
    ".git",
    ".hg",
    ".next",
    ".pnpm-store",
    ".svn",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "target",
    "vendor",
}
PROJECT_MARKERS = {
    "Cargo.toml",
    "Gemfile",
    "Makefile",
    "Package.swift",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "deno.json",
    "deno.jsonc",
    "go.mod",
    "manifest.json",
    "mix.exs",
    "package.json",
    "pnpm-workspace.yaml",
    "pom.xml",
    "pyproject.toml",
    "requirements.txt",
}


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "project"


def _metadata(path: Path) -> tuple[str, str]:
    manifest = path / "manifest.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text())
            title = str(data.get("name") or path.name)
            return slugify(title), title
        except (OSError, ValueError, TypeError):
            pass
    return path.name, path.name


def _make_project(path: Path) -> Project:
    name, title = _metadata(path)
    kind = "git" if (path / ".git").exists() else "local"
    return Project(name=name, path=path, title=title, kind=kind)


def discover(config: Config) -> list[Project]:
    found: dict[Path, Project] = {}

    def walk(path: Path, depth: int) -> None:
        try:
            entries = list(path.iterdir())
        except OSError:
            return
        names = {entry.name for entry in entries}
        is_project = ".git" in names or bool(names & PROJECT_MARKERS)
        if is_project:
            found[path.resolve()] = _make_project(path.resolve())
            if ".git" in names and not config.follow_nested_repos:
                return
        if depth >= config.max_depth:
            return
        children = sorted(
            (
                entry
                for entry in entries
                if entry.is_dir()
                and not entry.is_symlink()
                and not entry.name.startswith(".")
                and entry.name not in SKIP_DIRS
            ),
            key=lambda item: item.name.lower(),
        )
        for child in children:
            walk(child, depth + 1)

    for root in config.roots:
        if root.is_dir():
            walk(root, 0)
    return sorted(found.values(), key=lambda project: (project.name.lower(), str(project.path)))


def _score(query: str, project: Project) -> int:
    query = query.strip().lower()
    if not query:
        return 0
    fields = {project.name.lower(), project.title.lower(), project.path.name.lower()}
    best = 0
    for field in fields:
        if query == field:
            return 10_000
        if field.startswith(query):
            best = max(best, 9_000 - (len(field) - len(query)))
            continue
        if any(token.startswith(query) for token in re.split(r"[-_.\s]+", field) if token):
            best = max(best, 8_000 - (len(field) - len(query)))
            continue
        index = field.find(query)
        if index >= 0:
            best = max(best, 7_000 - index)
            continue
        ratio = SequenceMatcher(None, query, field).ratio()
        if ratio >= 0.6:
            best = max(best, int(3_000 + ratio * 1_000))
    return best


@dataclass(frozen=True)
class RankedProject:
    project: Project
    score: int


def rank_projects(query: str, projects: list[Project]) -> list[RankedProject]:
    ranked = [RankedProject(project, _score(query, project)) for project in projects]
    return sorted(
        (item for item in ranked if item.score > 0),
        key=lambda item: (-item.score, item.project.name.lower(), str(item.project.path)),
    )


def _project_for_git_root(path: Path) -> Project | None:
    result = run(["git", "rev-parse", "--show-toplevel"], cwd=path)
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return _make_project(Path(result.stdout.strip()).resolve())


def current_project(config: Config) -> Project | None:
    cwd = Path.cwd().resolve()
    git_project = _project_for_git_root(cwd)
    if git_project:
        return git_project
    containing = [
        project
        for project in discover(config)
        if cwd == project.path or project.path in cwd.parents
    ]
    if containing:
        return max(containing, key=lambda project: len(project.path.parts))
    return _make_project(cwd) if any((cwd / marker).exists() for marker in PROJECT_MARKERS) else None


def _pick_ranked(query: str, matches: list[RankedProject]) -> Project:
    if not is_interactive():
        choices = "\n".join(f"  {item.project.name}: {item.project.path}" for item in matches[:12])
        raise RepowrightError(f"Ambiguous project name {query!r}. Matches:\n{choices}")
    best = matches[0].score
    candidates = [item.project for item in matches if item.score >= best - 40][:12]
    selected = choose(
        f"Matches for {query!r}",
        candidates,
        label=lambda project: f"{project.name:<28} {project.path}",
    )
    if not selected:
        raise RepowrightError("No project selected.")
    return selected


def choose_project(config: Config) -> Project:
    projects = discover(config)
    if not projects:
        roots = ", ".join(str(root) for root in config.roots) or "(none)"
        raise RepowrightError(
            f"No projects found under {roots}. Configure discovery roots in {config.path}."
        )
    selected = choose(
        "Projects",
        projects,
        label=lambda project: f"{project.name:<28} {project.path}",
    )
    if not selected:
        raise RepowrightError("No project selected.")
    return selected


def resolve_project(
    query: str | None,
    config: Config,
    *,
    prefer_current: bool = False,
) -> Project:
    if not query:
        if prefer_current:
            project = current_project(config)
            if project:
                return project
        return choose_project(config)

    expanded = Path(query).expanduser()
    if expanded.is_dir():
        return _make_project(expanded.resolve())

    projects = discover(config)
    matches = rank_projects(query, projects)
    if not matches:
        raise RepowrightError(f"No project matches {query!r}.")
    top_score = matches[0].score
    top = [item for item in matches if item.score == top_score]
    if len(top) == 1:
        return top[0].project
    return _pick_ranked(query, matches)
