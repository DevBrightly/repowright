from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import TypeVar

from repowright.models import RepowrightError

T = TypeVar("T")


def is_interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def require_interactive() -> None:
    if not is_interactive():
        raise RepowrightError("This operation requires an interactive terminal.")


def confirm(prompt: str, *, default: bool = False) -> bool:
    require_interactive()
    gum = shutil.which("gum")
    if gum:
        command = [gum, "confirm", prompt, "--default=true" if default else "--default=false"]
        return subprocess.run(command, check=False).returncode == 0
    suffix = " [Y/n] " if default else " [y/N] "
    answer = input(prompt + suffix).strip().lower()
    if not answer:
        return default
    return answer in {"y", "yes"}


def prompt_text(prompt: str, *, default: str = "") -> str:
    require_interactive()
    suffix = f" [{default}]" if default else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer or default


def choose(
    prompt: str,
    options: Sequence[T],
    *,
    label: Callable[[T], str] = str,
) -> T | None:
    require_interactive()
    if not options:
        return None
    fzf = shutil.which("fzf")
    if fzf:
        rows = [label(option) for option in options]
        result = subprocess.run(
            [
                fzf,
                "--height=80%",
                "--reverse",
                "--border",
                f"--prompt={prompt} › ",
            ],
            input="\n".join(rows) + "\n",
            text=True,
            stdout=subprocess.PIPE,
            check=False,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        selected = result.stdout.rstrip("\n")
        return options[rows.index(selected)]

    print(prompt)
    for index, option in enumerate(options, 1):
        print(f"  {index}. {label(option)}")
    answer = input("Choice: ").strip()
    if not answer.isdigit():
        return None
    index = int(answer)
    return options[index - 1] if 0 < index <= len(options) else None
