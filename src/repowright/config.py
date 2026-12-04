from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from repowright.models import RepowrightError


DEFAULT_CONFIG = """\
[discovery]
roots = ["~/Projects"]
max_depth = 4
follow_nested_repos = false

[launch]
editor = ""
terminal = ""
git_gui = "lazygit"

[verification]
enabled = true
commands = []

[publish]
visibility = "private"
owner = ""
protocol = "auto"
ssh_alias = ""

[release]
version_files = []
changelog = "CHANGELOG.md"
tag_prefix = "v"

[docs]
root = "~/DeveloperDocs"
owner = ""
"""


@dataclass(frozen=True)
class Config:
    path: Path
    roots: tuple[Path, ...]
    max_depth: int = 4
    follow_nested_repos: bool = False
    editor: str = ""
    terminal: str = ""
    git_gui: str = "lazygit"
    verification_enabled: bool = True
    verification_commands: tuple[str, ...] = ()
    publish_visibility: str = "private"
    publish_owner: str = ""
    publish_protocol: str = "auto"
    publish_ssh_alias: str = ""
    release_version_files: tuple[str, ...] = ()
    release_changelog: str = "CHANGELOG.md"
    release_tag_prefix: str = "v"
    docs_root: Path = Path("~/DeveloperDocs").expanduser()
    docs_owner: str = ""


def default_config_path() -> Path:
    override = os.environ.get("REPOWRIGHT_CONFIG")
    if override:
        return Path(override).expanduser()
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config"))
    return (config_home / "repowright" / "config.toml").expanduser()


def _roots_from_environment() -> list[str]:
    raw = os.environ.get("REPOWRIGHT_ROOTS") or os.environ.get("PROJECT_ROOTS")
    if not raw:
        return []
    return [item for item in raw.split(os.pathsep) if item]


def _boolean(value: object, key: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise RepowrightError(f"{key} must be true or false.")


def _integer(value: object, key: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool):
        raise RepowrightError(f"{key} must be a whole number.")
    if isinstance(value, int):
        result = value
    elif isinstance(value, str) and value.strip().lstrip("+").isdigit():
        result = int(value.strip())
    else:
        raise RepowrightError(f"{key} must be a whole number.")
    if result < minimum:
        raise RepowrightError(f"{key} must be at least {minimum}.")
    return result


def _string(value: object, key: str) -> str:
    if not isinstance(value, str):
        raise RepowrightError(f"{key} must be a string.")
    return value


def _path_tuple(values: object, fallback: list[str]) -> tuple[Path, ...]:
    raw_values = values if isinstance(values, list) else fallback
    result: list[Path] = []
    for value in raw_values:
        if not isinstance(value, str) or not value.strip():
            continue
        path = Path(value).expanduser().resolve()
        if path not in result:
            result.append(path)
    return tuple(result)


def load_config(path: Path | None = None) -> Config:
    config_path = (path or default_config_path()).expanduser()
    data: dict[str, object] = {}
    if config_path.is_file():
        try:
            data = tomllib.loads(config_path.read_text())
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise RepowrightError(f"Could not read config {config_path}: {exc}") from exc

    discovery = data.get("discovery", {})
    launch = data.get("launch", {})
    verification = data.get("verification", {})
    publish = data.get("publish", {})
    release = data.get("release", {})
    docs = data.get("docs", {})
    if not all(
        isinstance(section, dict)
        for section in (discovery, launch, verification, publish, release, docs)
    ):
        raise RepowrightError(f"Config sections in {config_path} must be TOML tables.")

    configured_roots = discovery.get("roots", ["~/Projects"])
    if not isinstance(configured_roots, list):
        raise RepowrightError("discovery.roots must be a list of paths.")
    environment_roots = _roots_from_environment()
    if environment_roots:
        configured_roots = environment_roots

    visibility = _string(
        publish.get("visibility", "private"), "publish.visibility"
    ).lower()
    if visibility not in {"private", "public"}:
        raise RepowrightError("publish.visibility must be 'private' or 'public'.")
    protocol = _string(publish.get("protocol", "auto"), "publish.protocol").lower()
    if protocol not in {"auto", "https", "ssh"}:
        raise RepowrightError("publish.protocol must be 'auto', 'https', or 'ssh'.")

    commands = verification.get("commands", [])
    if not isinstance(commands, list) or not all(isinstance(item, str) for item in commands):
        raise RepowrightError("verification.commands must be a list of command strings.")

    version_files = release.get("version_files", [])
    if not isinstance(version_files, list) or not all(
        isinstance(item, str) for item in version_files
    ):
        raise RepowrightError("release.version_files must be a list of paths.")

    configured_editor = _string(launch.get("editor", ""), "launch.editor")
    configured_terminal = _string(launch.get("terminal", ""), "launch.terminal")
    configured_git_gui = _string(launch.get("git_gui", "lazygit"), "launch.git_gui")

    return Config(
        path=config_path,
        roots=_path_tuple(configured_roots, ["~/Projects"]),
        max_depth=_integer(discovery.get("max_depth", 4), "discovery.max_depth"),
        follow_nested_repos=_boolean(
            discovery.get("follow_nested_repos", False), "discovery.follow_nested_repos"
        ),
        editor=os.environ.get("REPOWRIGHT_EDITOR", configured_editor),
        terminal=os.environ.get("REPOWRIGHT_TERMINAL", configured_terminal),
        git_gui=configured_git_gui,
        verification_enabled=_boolean(
            verification.get("enabled", True), "verification.enabled"
        ),
        verification_commands=tuple(commands),
        publish_visibility=visibility,
        publish_owner=os.environ.get(
            "REPOWRIGHT_GITHUB_OWNER",
            os.environ.get(
                "PROJECT_GITHUB_OWNER",
                _string(publish.get("owner", ""), "publish.owner"),
            ),
        ),
        publish_protocol=protocol,
        publish_ssh_alias=_string(publish.get("ssh_alias", ""), "publish.ssh_alias"),
        release_version_files=tuple(version_files),
        release_changelog=_string(
            release.get("changelog", "CHANGELOG.md"),
            "release.changelog",
        ),
        release_tag_prefix=_string(
            release.get("tag_prefix", "v"),
            "release.tag_prefix",
        ),
        docs_root=Path(
            _string(docs.get("root", "~/DeveloperDocs"), "docs.root")
        ).expanduser().resolve(),
        docs_owner=_string(docs.get("owner", ""), "docs.owner"),
    )


def write_starter_config(path: Path, *, force: bool = False) -> Path:
    target = path.expanduser()
    if target.exists() and not force:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(DEFAULT_CONFIG)
    return target
