from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from repowright.config import Config
from repowright.models import Project, RepowrightError


def _launch(args: list[str]) -> None:
    try:
        subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
        )
    except OSError as exc:
        raise RepowrightError(str(exc)) from exc


def _configured_command(template: str, path: Path) -> list[str]:
    args = shlex.split(template, posix=os.name != "nt")
    if not args:
        raise RepowrightError("Configured launcher command is empty.")
    if any("{path}" in arg for arg in args):
        return [arg.replace("{path}", str(path)) for arg in args]
    return [*args, str(path)]


def open_editor(project: Project, config: Config) -> None:
    if config.editor:
        _launch(_configured_command(config.editor, project.path))
        return
    for candidate in ("omarchy-launch-editor", "code", "cursor", "zed", "subl"):
        if shutil.which(candidate):
            _launch([candidate, str(project.path)])
            return
    for candidate in ("xdg-open", "open"):
        if shutil.which(candidate):
            _launch([candidate, str(project.path)])
            return
    raise RepowrightError(
        "No editor launcher found. Set launch.editor in the RepoWright config."
    )


def _terminal_args(tool: str, path: Path, command: list[str] | None = None) -> list[str]:
    name = Path(tool).name
    if name == "xdg-terminal-exec":
        args = [tool, f"--dir={path}"]
    elif name == "kitty":
        args = [tool, "--directory", str(path)]
    elif name == "foot":
        args = [tool, f"--working-directory={path}"]
    elif name == "alacritty":
        args = [tool, "--working-directory", str(path)]
    elif name == "wezterm":
        args = [tool, "start", "--cwd", str(path)]
    elif name == "konsole":
        args = [tool, "--workdir", str(path)]
    elif name == "gnome-terminal":
        args = [tool, f"--working-directory={path}"]
    elif name == "wt":
        args = [tool, "-d", str(path)]
    elif name == "open":
        args = [tool, "-a", "Terminal", str(path)]
    else:
        args = [tool, str(path)]
    if command:
        if name == "xdg-terminal-exec":
            args.extend(["-e", *command])
        elif name == "wezterm":
            args.extend(["--", *command])
        else:
            args.extend(["-e", *command])
    return args


def terminal_tool(config: Config) -> str | None:
    if config.terminal:
        args = shlex.split(config.terminal, posix=os.name != "nt")
        return args[0] if args else None
    for candidate in (
        "xdg-terminal-exec",
        "kitty",
        "foot",
        "alacritty",
        "wezterm",
        "konsole",
        "gnome-terminal",
        "wt",
        "open",
    ):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def open_terminal(project: Project, config: Config, command: list[str] | None = None) -> None:
    if config.terminal:
        template = config.terminal
        if command and "{path}" in template:
            args = _configured_command(template, project.path)
        elif command:
            args = _configured_command(template, project.path)
        else:
            args = _configured_command(template, project.path)
        if command:
            args.extend(["-e", *command])
        _launch(args)
        return
    tool = terminal_tool(config)
    if not tool:
        raise RepowrightError(
            "No terminal launcher found. Set launch.terminal in the RepoWright config."
        )
    _launch(_terminal_args(tool, project.path, command))


def open_git_gui(project: Project, config: Config) -> None:
    gui = shlex.split(config.git_gui, posix=os.name != "nt")
    if not gui:
        raise RepowrightError("launch.git_gui is empty.")
    if not shutil.which(gui[0]):
        raise RepowrightError(
            f"{gui[0]} is not installed. Set launch.git_gui or install the command."
        )
    open_terminal(project, config, gui)


def open_path(path: Path, config: Config) -> None:
    project = Project(name=path.name, path=path, title=path.name, kind="local")
    open_editor(project, config)
