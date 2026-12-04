from __future__ import annotations

import json
import re
import shlex
import tomllib
from datetime import date
from pathlib import Path

from repowright.config import Config
from repowright.gitops import (
    push_project,
    run_verification,
    summary,
    verification_commands,
)
from repowright.models import Project, RepowrightError
from repowright.process import run, run_live
from repowright.ui import confirm

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?$")
PY_VERSION = re.compile(r'(?m)^__version__\s*=\s*"([^"]+)"')
JSON_VERSION = r'("version"\s*:\s*")'
TOML_VERSION = r'(?m)^(\s*version\s*=\s*")'


def bump_version(current: str, change: str) -> str:
    match = SEMVER.fullmatch(current.strip())
    if not match:
        raise RepowrightError(f"Cannot bump unrecognized version {current!r}.")
    major, minor, patch = (int(part) for part in match.groups())
    normalized = change.strip().lower()
    if normalized == "major":
        return f"{major + 1}.0.0"
    if normalized == "minor":
        return f"{major}.{minor + 1}.0"
    if normalized == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if SEMVER.fullmatch(change.strip()):
        return change.strip()
    raise RepowrightError("Version must be patch, minor, major, or an explicit X.Y.Z.")


def _read_version(path: Path) -> str | None:
    try:
        text = path.read_text()
    except OSError as exc:
        raise RepowrightError(f"Could not read {path}: {exc}") from exc

    if path.suffix == ".json":
        try:
            data = json.loads(text)
        except ValueError:
            return None
        version = data.get("version") if isinstance(data, dict) else None
        return version if isinstance(version, str) else None

    if path.name in {"pyproject.toml", "Cargo.toml"}:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            return None
        for table in ("project", "package"):
            section = data.get(table)
            if isinstance(section, dict) and isinstance(section.get("version"), str):
                return section["version"]
        return None

    if path.suffix == ".py":
        match = PY_VERSION.search(text)
        return match.group(1) if match else None

    return None


def _version_paths(project: Project, config: Config) -> list[Path]:
    if config.release_version_files:
        paths: list[Path] = []
        for item in config.release_version_files:
            path = Path(item).expanduser()
            if not path.is_absolute():
                path = project.path / path
            paths.append(path)
        missing = [path for path in paths if not path.is_file()]
        if missing:
            names = ", ".join(str(path) for path in missing)
            raise RepowrightError(f"Configured version file(s) not found: {names}")
        for path in paths:
            _relative_to_project(path.resolve(), project)
        return list(dict.fromkeys(paths))

    candidates: list[Path] = []
    for name in ("package.json", "manifest.json", "pyproject.toml", "Cargo.toml"):
        path = project.path / name
        if path.is_file():
            candidates.append(path)
    for path in (
        project.path / "src" / project.name / "__init__.py",
        project.path / project.name / "__init__.py",
        project.path / "__init__.py",
    ):
        if path.is_file():
            try:
                if PY_VERSION.search(path.read_text()):
                    candidates.append(path)
                    break
            except OSError:
                continue
    return list(dict.fromkeys(candidates))


def _write_version(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if path.suffix == ".json":
        pattern = re.compile(JSON_VERSION + re.escape(old) + r'(")')
        updated, count = pattern.subn(
            lambda match: match.group(1) + new + match.group(2), text, count=1
        )
        if not count:
            try:
                data = json.loads(text)
            except ValueError as exc:
                raise RepowrightError(f"Could not update version in {path}: {exc}") from exc
            if not isinstance(data, dict) or data.get("version") != old:
                raise RepowrightError(f"Could not find version {old!r} in {path}.")
            data["version"] = new
            updated = json.dumps(data, indent=2) + "\n"
    elif path.name in {"pyproject.toml", "Cargo.toml"}:
        pattern = re.compile(TOML_VERSION + re.escape(old) + r'(")')
        updated, count = pattern.subn(
            lambda match: match.group(1) + new + match.group(2), text, count=1
        )
        if not count:
            raise RepowrightError(f"Could not find version {old!r} in {path}.")
    elif path.suffix == ".py":
        pattern = re.compile(r'(?m)^(__version__\s*=\s*")' + re.escape(old) + r'(")')
        updated, count = pattern.subn(
            lambda match: match.group(1) + new + match.group(2), text, count=1
        )
        if not count:
            raise RepowrightError(f"Could not find __version__ {old!r} in {path}.")
    else:
        raise RepowrightError(f"Unsupported version file: {path}")

    path.write_text(updated)
    if _read_version(path) != new:
        path.write_text(text)
        raise RepowrightError(f"Could not confirm the new version in {path}.")


def _relative_to_project(path: Path, project: Project) -> str:
    try:
        return str(path.relative_to(project.path))
    except ValueError as exc:
        raise RepowrightError(
            f"{path} is outside {project.path}; release files must be in the project."
        ) from exc


def _updated_changelog(text: str, version: str) -> tuple[str, str]:
    if re.search(rf"(?m)^## \[{re.escape(version)}\]", text):
        raise RepowrightError(f"The changelog already has a section for {version}.")
    heading = f"## [{version}] - {date.today().isoformat()}"
    unreleased = "## [Unreleased]"
    if unreleased in text:
        return text.replace(unreleased, f"{unreleased}\n\n{heading}", 1), heading
    first_section = re.search(r"(?m)^## \[", text)
    if first_section:
        return text[: first_section.start()] + heading + "\n\n" + text[first_section.start() :], heading
    title = re.search(r"(?m)^# .+$", text)
    if title:
        return text[: title.end()] + "\n\n" + heading + "\n" + text[title.end() :], heading
    return heading + "\n\n" + text, heading


def release_project(
    project: Project,
    config: Config,
    change: str,
    *,
    yes: bool = False,
    dry_run: bool = False,
    push: bool = False,
    verify: bool = True,
    changelog: bool = True,
) -> None:
    project_summary = summary(project)
    if not project_summary.is_git:
        raise RepowrightError(f"{project.title} is not a Git repository.")
    if project_summary.changed:
        raise RepowrightError(
            "The working tree has changes. Save or discard them before releasing."
        )

    paths = _version_paths(project, config)
    if not paths:
        raise RepowrightError(
            "No version file found. Set release.version_files in the RepoWright config."
        )
    versions: list[tuple[Path, str]] = []
    for path in paths:
        version = _read_version(path)
        if not version:
            raise RepowrightError(f"Could not read a version from {path}.")
        versions.append((path, version))
    unique = {version for _, version in versions}
    if len(unique) != 1:
        details = "\n".join(f"  {path}: {version}" for path, version in versions)
        raise RepowrightError(f"Version files disagree:\n{details}")
    current = unique.pop()
    new_version = bump_version(current, change)
    tag = f"{config.release_tag_prefix}{new_version}"
    existing_tag = run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],
        cwd=project.path,
    )
    if existing_tag.returncode == 0:
        raise RepowrightError(f"Tag {tag} already exists.")

    changelog_path: Path | None = None
    updated_changelog: str | None = None
    heading: str | None = None
    if changelog:
        changelog_path = project.path / config.release_changelog
        if not changelog_path.is_file():
            raise RepowrightError(
                f"Changelog not found: {changelog_path}. "
                "Create it, configure release.changelog, or pass --no-changelog."
            )
        updated_changelog, heading = _updated_changelog(
            changelog_path.read_text(),
            new_version,
        )

    verify_commands = verification_commands(project, config) if verify else []
    print(f"{project.title} · {project_summary.branch}")
    print(f"Release: {current} → {new_version}")
    for path, version in versions:
        print(f"  {_relative_to_project(path, project)}: {version} → {new_version}")
    if changelog_path and heading:
        print(
            f"  {_relative_to_project(changelog_path, project)}: add {heading}"
        )
    if verify_commands:
        print("Verification: " + ", ".join(shlex.join(item) for item in verify_commands))
    else:
        print("Verification: none")
    print(f"Commit: chore: release {tag}")
    print(f"Tag: {tag}")
    print(f"Push: {'yes' if push else 'no'}")
    print()

    if dry_run:
        print("Dry run: no files, commits, tags, or pushes were created.")
        return
    if not yes and not confirm(f"Release {project.title} {new_version}?", default=False):
        raise RepowrightError("Cancelled before releasing.")

    if verify_commands:
        run_verification(
            project,
            config,
            failure_message="Verification failed. No release files were changed.",
        )

    originals = {path: path.read_text() for path in paths}
    if changelog_path:
        originals[changelog_path] = changelog_path.read_text()
    try:
        for path, version in versions:
            _write_version(path, version, new_version)
        if changelog_path and updated_changelog:
            changelog_path.write_text(updated_changelog)
    except Exception:
        for path, text in originals.items():
            path.write_text(text)
        raise

    relative_paths = [_relative_to_project(path, project) for path in originals]
    add = run(["git", "add", "--", *relative_paths], cwd=project.path)
    if add.returncode != 0:
        for path, text in originals.items():
            path.write_text(text)
        run(["git", "reset"], cwd=project.path)
        raise RepowrightError(add.stderr.strip() or "Could not stage release files.")

    commit = run(
        ["git", "commit", "-m", f"chore: release {tag}"],
        cwd=project.path,
        timeout=120,
    )
    if commit.returncode != 0:
        for path, text in originals.items():
            path.write_text(text)
        run(["git", "reset"], cwd=project.path)
        raise RepowrightError(
            commit.stderr.strip() or commit.stdout.strip() or "Release commit failed."
        )
    print(commit.stdout.strip())

    tag_result = run(["git", "tag", "-a", tag, "-m", tag], cwd=project.path)
    if tag_result.returncode != 0:
        raise RepowrightError(
            f"The release commit was created, but tag {tag} failed: "
            f"{tag_result.stderr.strip() or 'unknown error'}"
        )
    print(f"Tagged {tag}.")

    if push:
        push_project(project, yes=True)
        tag_push = run_live(["git", "push", "origin", tag], cwd=project.path)
        if tag_push.returncode != 0:
            raise RepowrightError(
                f"The branch was pushed, but tag {tag} was not. Push it manually."
            )
        print(f"Pushed {tag}.")
    else:
        print(
            f"Release committed locally. Push later with `rw push` and "
            f"`git push origin {tag}`."
        )
