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
    docs = data.get("docs", {})
    if not all(
        isinstance(section, dict)
        for section in (discovery, launch, verification, publish, docs)
    ):
        raise RepowrightError(f"Config sections in {config_path} must be TOML tables.")

    configured_roots = discovery.get("roots", ["~/Projects"])
    environment_roots = _roots_from_environment()
    if environment_roots:
        configured_roots = environment_roots

    visibility = str(publish.get("visibility", "private")).lower()
    if visibility not in {"private", "public"}:
        raise RepowrightError("publish.visibility must be 'private' or 'public'.")
    protocol = str(publish.get("protocol", "auto")).lower()
    if protocol not in {"auto", "https", "ssh"}:
        raise RepowrightError("publish.protocol must be 'auto', 'https', or 'ssh'.")

    commands = verification.get("commands", [])
    if not isinstance(commands, list) or not all(isinstance(item, str) for item in commands):
        raise RepowrightError("verification.commands must be a list of command strings.")

    return Config(
        path=config_path,
        roots=_path_tuple(configured_roots, ["~/Projects"]),
        max_depth=int(discovery.get("max_depth", 4)),
        follow_nested_repos=bool(discovery.get("follow_nested_repos", False)),
        editor=os.environ.get("REPOWRIGHT_EDITOR", str(launch.get("editor", ""))),
        terminal=os.environ.get("REPOWRIGHT_TERMINAL", str(launch.get("terminal", ""))),
        git_gui=str(launch.get("git_gui", "lazygit")),
        verification_enabled=bool(verification.get("enabled", True)),
        verification_commands=tuple(commands),
        publish_visibility=visibility,
        publish_owner=os.environ.get(
            "REPOWRIGHT_GITHUB_OWNER",
            os.environ.get("PROJECT_GITHUB_OWNER", str(publish.get("owner", ""))),
        ),
        publish_protocol=protocol,
        publish_ssh_alias=str(publish.get("ssh_alias", "")),
        docs_root=Path(str(docs.get("root", "~/DeveloperDocs"))).expanduser().resolve(),
        docs_owner=str(docs.get("owner", "")),
    )


def write_starter_config(path: Path, *, force: bool = False) -> Path:
    target = path.expanduser()
    if target.exists() and not force:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(DEFAULT_CONFIG)
    return target
