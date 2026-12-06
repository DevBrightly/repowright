from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from repowright import __version__
from repowright.config import Config, default_config_path, load_config, write_starter_config
from repowright.discovery import (
    choose_project,
    current_project,
    discover,
    resolve_project,
)
from repowright.display import BOLD, CYAN, paint, render_project_list, supports_color
from repowright.docs import (
    complete_brief,
    create_brief,
    list_briefs,
    open_project_docs,
)
from repowright.gitops import (
    check_project,
    push_project,
    save_project,
    ship_project,
    summary,
)
from repowright.models import Project, RepowrightError
from repowright.platform import open_editor, open_git_gui, open_terminal
from repowright.pr import create_pr, merge_pr, pr_status
from repowright.process import run
from repowright.publish import publish_project
from repowright.release import SEMVER, release_project
from repowright.ui import choose, is_interactive, prompt_text


COMMANDS = (
    "list",
    "status",
    "path",
    "current",
    "open",
    "terminal",
    "git",
    "docs",
    "doctor",
    "init",
    "check",
    "release",
    "pr",
    "save",
    "push",
    "ship",
    "publish",
    "brief",
    "completion",
    "shell-init",
)


def _config(args: argparse.Namespace) -> Config:
    return load_config(Path(args.config) if args.config else None)


def _selected(args: argparse.Namespace, config: Config, *, current: bool = True) -> Project:
    return resolve_project(args.name, config, prefer_current=current)


def command_list(args: argparse.Namespace) -> None:
    projects = discover(_config(args))
    if args.names:
        for project in projects:
            print(project.name)
        return
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "name": project.name,
                        "title": project.title,
                        "kind": project.kind,
                        "path": str(project.path),
                        **summary(project).__dict__,
                    }
                    for project in projects
                ],
                indent=2,
            )
        )
        return
    summaries = {project.path: summary(project) for project in projects}
    color = supports_color(no_color=args.no_color)
    print(paint(f"RepoWright · {len(projects)} projects", BOLD + CYAN, enabled=color))
    print()
    print(
        render_project_list(
            projects,
            summaries,
            color=color,
            show_paths=args.paths,
        )
    )


def _print_status(project: Project) -> None:
    project_summary = summary(project)
    print(f"Project: {project.title}")
    print(f"Path: {project.path}")
    print(f"Type: {project.kind}")
    print(f"Git: {'yes' if project_summary.is_git else 'no'}")
    if project_summary.is_git:
        print(f"Branch: {project_summary.branch}")
        print(f"Changed files: {project_summary.changed}")
        print(f"Ahead/behind: {project_summary.ahead}/{project_summary.behind}")
        print(f"Origin: {project_summary.remote or 'not configured'}")
        porcelain = run(
            ["git", "status", "--short", "--branch"],
            cwd=project.path,
        ).stdout.rstrip()
        if porcelain:
            print("\n" + porcelain)


def command_status(args: argparse.Namespace) -> None:
    config = _config(args)
    if args.name:
        _print_status(resolve_project(args.name, config))
        return
    projects = discover(config)
    summaries = {project.path: summary(project) for project in projects}
    color = supports_color(no_color=args.no_color)
    print(paint(f"RepoWright · {len(projects)} projects", BOLD + CYAN, enabled=color))
    print()
    print(
        render_project_list(
            projects,
            summaries,
            color=color,
            show_paths=args.paths,
        )
    )


def command_path(args: argparse.Namespace) -> None:
    config = _config(args)
    project = resolve_project(args.name, config) if args.name else choose_project(config)
    print(project.path)


def command_current(args: argparse.Namespace) -> None:
    project = current_project(_config(args))
    if not project:
        raise RepowrightError("The current directory is not inside a detected project.")
    if args.json:
        print(
            json.dumps(
                {
                    "name": project.name,
                    "title": project.title,
                    "kind": project.kind,
                    "path": str(project.path),
                }
            )
        )
    else:
        print(project.path)


def command_open(args: argparse.Namespace) -> None:
    config = _config(args)
    project = _selected(args, config)
    open_editor(project, config)
    print(f"Opened {project.path}")


def command_terminal(args: argparse.Namespace) -> None:
    config = _config(args)
    project = _selected(args, config)
    open_terminal(project, config)
    print(f"Opened terminal in {project.path}")


def command_git(args: argparse.Namespace) -> None:
    config = _config(args)
    project = _selected(args, config)
    if not summary(project).is_git:
        raise RepowrightError(f"{project.name} is not a Git repository.")
    open_git_gui(project, config)
    print(f"Opened {config.git_gui} in {project.path}")


def command_docs(args: argparse.Namespace) -> None:
    config = _config(args)
    project = _selected(args, config)
    print(f"Opened {open_project_docs(project, config)}")


def command_init(args: argparse.Namespace) -> None:
    path = Path(args.config).expanduser() if args.config else default_config_path()
    existing = path.exists()
    write_starter_config(path, force=args.force)
    print(f"{'Updated' if existing else 'Created'} {path}")
    print("Review discovery.roots, then run `rw doctor`.")


def command_doctor(args: argparse.Namespace) -> None:
    try:
        config = _config(args)
        config_error = ""
    except RepowrightError as exc:
        config = load_config(None)
        config_error = str(exc)
    print(f"RepoWright {__version__}")
    print(f"Config: {config.path} ({'found' if config.path.is_file() else 'not created'})")
    if config_error:
        print(f"Config error: {config_error}")
    print("\nProject roots:")
    for root in config.roots:
        print(f"  {'✓' if root.is_dir() else '✗'} {root}")
    print("\nTools:")
    for tool in ("git", "gh", "fzf", "gum", config.git_gui):
        path = shutil.which(tool)
        print(f"  {'✓' if path else '✗'} {tool}" + (f" — {path}" if path else " (optional)"))
    if args.name:
        project = resolve_project(args.name, config)
        project_summary = summary(project)
        print("\nProject:")
        print(f"  Path: {project.path}")
        print(f"  Git: {'yes' if project_summary.is_git else 'no'}")
        if project_summary.is_git:
            print(f"  Branch: {project_summary.branch}")
            print(f"  Origin: {project_summary.remote or 'not configured'}")
    print("\nGitHub CLI:")
    gh = shutil.which("gh")
    if gh:
        auth = run([gh, "auth", "status"])
        print("  " + (auth.stdout + auth.stderr).strip().replace("\n", "\n  "))
    else:
        print("  unavailable")
    if config.roots:
        print(f"\nProjects discovered: {len(discover(config))}")
    print("\nRead-only diagnosis complete.")


def command_check(args: argparse.Namespace) -> None:
    config = _config(args)
    check_project(_selected(args, config), config)


def _release_request(items: list[str]) -> tuple[str | None, str]:
    if len(items) > 2:
        raise RepowrightError("Usage: rw release [PROJECT] [patch|minor|major|X.Y.Z]")
    if not items:
        return None, "patch"
    if len(items) == 1:
        item = items[0]
        if item in {"patch", "minor", "major"} or SEMVER.fullmatch(item):
            return None, item
        return item, "patch"
    return items[0], items[1]


def command_release(args: argparse.Namespace) -> None:
    config = _config(args)
    project_name, change = _release_request(args.items)
    if project_name:
        project = resolve_project(project_name, config)
    else:
        project = resolve_project(None, config, prefer_current=True)
    release_project(
        project,
        config,
        change,
        yes=args.yes,
        dry_run=args.dry_run,
        push=args.push,
        verify=not args.no_verify,
        changelog=not args.no_changelog,
    )


def command_pr_create(args: argparse.Namespace) -> None:
    config = _config(args)
    create_pr(
        _selected(args, config),
        title=args.title,
        body=args.body,
        base=args.base,
        draft=args.draft,
        yes=args.yes,
        dry_run=args.dry_run,
    )


def command_pr_status(args: argparse.Namespace) -> None:
    config = _config(args)
    pr_status(_selected(args, config), json_output=args.json)


def command_pr_merge(args: argparse.Namespace) -> None:
    config = _config(args)
    if args.rebase:
        strategy = "rebase"
    elif args.merge_commit:
        strategy = "merge"
    else:
        strategy = "squash"
    merge_pr(
        _selected(args, config),
        strategy=strategy,
        delete_branch=not args.keep_branch,
        wait=args.wait,
        timeout=args.timeout,
        yes=args.yes,
        dry_run=args.dry_run,
    )


def command_save(args: argparse.Namespace) -> None:
    config = _config(args)
    save_project(
        _selected(args, config),
        config,
        message=args.message,
        yes=args.yes,
        verify=not args.no_verify,
        dry_run=args.dry_run,
        paths=args.only,
        patch=args.patch,
    )


def command_push(args: argparse.Namespace) -> None:
    push_project(_selected(args, _config(args)), yes=args.yes)


def command_ship(args: argparse.Namespace) -> None:
    config = _config(args)
    ship_project(
        _selected(args, config),
        config,
        message=args.message,
        yes=args.yes,
        verify=not args.no_verify,
        dry_run=args.dry_run,
        paths=args.only,
        patch=args.patch,
    )


def command_publish(args: argparse.Namespace) -> None:
    config = _config(args)
    visibility = args.visibility
    if args.private:
        visibility = "private"
    elif args.public:
        visibility = "public"
    publish_project(
        _selected(args, config),
        config,
        owner=args.owner,
        repo=args.repo,
        visibility=visibility,
        description=args.description,
        message=args.message,
        push=args.push,
        yes=args.yes,
        dry_run=args.dry_run,
        allow_sensitive=args.allow_sensitive,
    )


def command_brief(args: argparse.Namespace) -> None:
    config = _config(args)
    items = args.items
    if not items or items[0] == "list":
        project = resolve_project(items[1], config) if len(items) > 1 else None
        rows = list_briefs(config, project)
        if not rows:
            print("No build briefs yet.")
            return
        print(f"{'PROJECT':<28} {'BRIEF':<30} STATUS")
        for project_name, topic, status in rows:
            print(f"{project_name:<28} {topic:<30} {status}")
        return
    if items[0] == "done":
        if len(items) != 3:
            raise RepowrightError("Usage: rw brief done PROJECT TOPIC")
        print(f"Completed: {complete_brief(resolve_project(items[1], config), items[2], config)}")
        return
    if len(items) != 2:
        raise RepowrightError(
            "Usage: rw brief PROJECT TOPIC\n"
            "       rw brief list [PROJECT]\n"
            "       rw brief done PROJECT TOPIC"
        )
    objective = args.objective
    if not objective and is_interactive():
        objective = prompt_text("What outcome should this build create?")
    path = create_brief(
        resolve_project(items[0], config),
        items[1],
        config,
        title=args.title,
        objective=objective,
        no_open=args.no_open,
        print_prompt=args.print_prompt,
    )
    print(f"Build brief: {path}")


def _shell_init(shell: str) -> str:
    common_zsh = """\
rw() {
  if [[ "$1" == "cd" ]]; then
    shift
    local repowright_path
    repowright_path="$(command rw path "$@")" || return
    builtin cd -- "$repowright_path"
  else
    command rw "$@"
  fi
}
"""
    bash = """\
rw() {
  if [[ "$1" == "cd" ]]; then
    shift
    local repowright_path
    repowright_path="$(command rw path "$@")" || return
    builtin cd -- "$repowright_path"
  else
    command rw "$@"
  fi
}
"""
    fish = """\
function rw
    if test "$argv[1]" = "cd"
        set -l repowright_path (command rw path $argv[2..-1])
        or return
        builtin cd -- $repowright_path
    else
        command rw $argv
    end
end
"""
    if shell in {"zsh", "bash"}:
        return common_zsh if shell == "zsh" else bash
    if shell == "fish":
        return fish
    raise RepowrightError("Supported shells: bash, zsh, fish.")


def _completion(shell: str) -> str:
    command_words = " ".join(COMMANDS)
    if shell == "bash":
        return f"""\
_rw_complete() {{
  local cur prev project_commands
  cur="${{COMP_WORDS[COMP_CWORD]}}"
  prev="${{COMP_WORDS[COMP_CWORD-1]}}"
  if [[ $COMP_CWORD -eq 1 ]]; then
    COMPREPLY=( $(compgen -W "{command_words}" -- "$cur") )
    return
  fi
  project_commands="status path open terminal git docs check release pr save push ship publish brief"
  if [[ " $project_commands " == *" ${{COMP_WORDS[1]}} "* ]]; then
    COMPREPLY=( $(compgen -W "$(command rw list --names 2>/dev/null)" -- "$cur") )
  fi
}}
complete -F _rw_complete rw repowright projects project
"""
    if shell == "zsh":
        return f"""\
#compdef rw repowright projects project
_rw() {{
  local -a commands projects
  commands=({command_words})
  if (( CURRENT == 2 )); then
    _describe 'command' commands
    return
  fi
  case $words[2] in
    status|path|open|terminal|git|docs|check|release|pr|save|push|ship|publish|brief)
      projects=(${{(f)"$(command rw list --names 2>/dev/null)"}})
      _describe 'project' projects
      ;;
  esac
}}
_rw "$@"
"""
    if shell == "fish":
        return f"""\
complete -c rw -f
for cmd in {command_words}
    complete -c rw -n "__fish_use_subcommand" -a $cmd
end
complete -c rw -n "__fish_seen_subcommand_from status path open terminal git docs check release pr save push ship publish brief" -a "(command rw list --names 2>/dev/null)"
"""
    raise RepowrightError("Supported shells: bash, zsh, fish.")


def command_completion(args: argparse.Namespace) -> None:
    shell = args.shell or Path(os.environ.get("SHELL", "bash")).name
    print(_completion(shell))


def command_shell_init(args: argparse.Namespace) -> None:
    shell = args.shell or Path(os.environ.get("SHELL", "bash")).name
    print(_shell_init(shell))


def interactive() -> None:
    config = load_config(None)
    project = choose_project(config)
    actions = ("status", "open", "terminal", "git", "docs", "ship")
    action = choose("Action", actions)
    if not action:
        raise RepowrightError("No action selected.")
    if action == "status":
        _print_status(project)
    elif action == "open":
        open_editor(project, config)
    elif action == "terminal":
        open_terminal(project, config)
    elif action == "git":
        open_git_gui(project, config)
    elif action == "docs":
        open_project_docs(project, config)
    elif action == "ship":
        message = prompt_text("Commit message") if summary(project).changed else None
        ship_project(project, config, message=message)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rw",
        description="Find, open, ship, and publish local projects from anywhere.",
        epilog=(
            "Examples:\n"
            "  rw ship campaign -m \"fix task filters\"\n"
            "  rw publish campaign --private --push\n"
            "  eval \"$(rw shell-init zsh)\""
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"RepoWright {__version__}")
    parser.add_argument("--config", help="Path to config.toml")
    sub = parser.add_subparsers(dest="command")

    list_parser = sub.add_parser("list", aliases=["ls"], help="list discovered projects")
    list_parser.add_argument("--json", action="store_true")
    list_parser.add_argument("--names", action="store_true", help="print project names only")
    list_parser.add_argument("--paths", action="store_true", help="always show project paths")
    list_parser.add_argument("--no-color", action="store_true")
    list_parser.set_defaults(func=command_list)

    status = sub.add_parser("status", help="show one project or all projects")
    status.add_argument("name", nargs="?")
    status.add_argument("--paths", action="store_true", help="always show project paths")
    status.add_argument("--no-color", action="store_true")
    status.set_defaults(func=command_status)

    path = sub.add_parser("path", help="print a project path")
    path.add_argument("name", nargs="?")
    path.set_defaults(func=command_path)

    current = sub.add_parser("current", help="print the current project path")
    current.add_argument("--json", action="store_true")
    current.set_defaults(func=command_current)

    for name, help_text, function, add_name in (
        ("open", "open a project in the configured editor", command_open, True),
        ("terminal", "open a terminal in a project", command_terminal, True),
        ("git", "open the configured Git GUI in a project", command_git, True),
        ("docs", "open a project's docs", command_docs, True),
        ("doctor", "inspect configuration and authentication", command_doctor, True),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("name", nargs="?" if add_name else None)
        command.set_defaults(func=function)

    init = sub.add_parser("init", help="create a starter config file")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=command_init)

    check = sub.add_parser("check", help="run the project's verification commands")
    check.add_argument("name", nargs="?")
    check.set_defaults(func=command_check)

    release = sub.add_parser(
        "release",
        help="bump versions, update the changelog, and tag",
        epilog=(
            "Examples:\n"
            "  rw release patch\n"
            "  rw release minor\n"
            "  rw release campaign 1.2.0\n"
            "  rw release minor --push"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    release.add_argument(
        "items",
        nargs="*",
        metavar="PROJECT|VERSION",
        help="optional project name and patch/minor/major/X.Y.Z",
    )
    release.add_argument("--no-verify", action="store_true")
    release.add_argument("--no-changelog", action="store_true")
    release.add_argument("--push", action="store_true", help="push the release commit and tag")
    release.add_argument("--yes", action="store_true", help="skip confirmation")
    release.add_argument("--dry-run", action="store_true")
    release.set_defaults(func=command_release)

    pr = sub.add_parser("pr", help="create, inspect, and merge pull requests")
    pr_sub = pr.add_subparsers(dest="pr_command", required=True)

    pr_create = pr_sub.add_parser("create", help="push the branch and open a pull request")
    pr_create.add_argument("name", nargs="?", help="project name")
    pr_create.add_argument("-t", "--title")
    pr_create.add_argument("-b", "--body")
    pr_create.add_argument("--base", help="base branch (defaults to the repository default)")
    pr_create.add_argument("--draft", action="store_true")
    pr_create.add_argument("--yes", action="store_true", help="skip confirmation")
    pr_create.add_argument("--dry-run", action="store_true")
    pr_create.set_defaults(func=command_pr_create)

    pr_status_parser = pr_sub.add_parser("status", help="show the current branch's pull request")
    pr_status_parser.add_argument("name", nargs="?", help="project name")
    pr_status_parser.add_argument("--json", action="store_true")
    pr_status_parser.set_defaults(func=command_pr_status)

    pr_merge = pr_sub.add_parser("merge", help="merge the current branch's pull request")
    pr_merge.add_argument("name", nargs="?", help="project name")
    strategy = pr_merge.add_mutually_exclusive_group()
    strategy.add_argument("--squash", action="store_true", help="squash commits (default)")
    strategy.add_argument(
        "--merge",
        dest="merge_commit",
        action="store_true",
        help="create a merge commit",
    )
    strategy.add_argument("--rebase", action="store_true", help="rebase and fast-forward")
    pr_merge.add_argument(
        "--keep-branch",
        action="store_true",
        help="keep the head branch after merging",
    )
    pr_merge.add_argument(
        "--wait",
        action="store_true",
        help="wait for running checks before merging",
    )
    pr_merge.add_argument(
        "--timeout",
        type=int,
        default=900,
        metavar="SECONDS",
        help="how long --wait should wait (default: 900)",
    )
    pr_merge.add_argument("--yes", action="store_true", help="skip confirmation")
    pr_merge.add_argument("--dry-run", action="store_true")
    pr_merge.set_defaults(func=command_pr_merge)

    for name, help_text, function in (
        ("save", "preview and create a local commit", command_save),
        ("push", "push committed changes", command_push),
        ("ship", "commit and push with one review gate", command_ship),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("name", nargs="?")
        command.add_argument("--yes", action="store_true", help="skip confirmation")
        if name != "push":
            command.add_argument("-m", "--message")
            command.add_argument("--no-verify", action="store_true")
            command.add_argument("--dry-run", action="store_true")
            command.add_argument(
                "--only",
                action="append",
                metavar="PATH",
                help="stage only this path (repeatable)",
            )
            command.add_argument(
                "-p",
                "--patch",
                action="store_true",
                help="choose hunks interactively",
            )
        command.set_defaults(func=function)

    publish = sub.add_parser("publish", help="create and connect a GitHub repository")
    publish.add_argument("name", nargs="?")
    publish.add_argument("--owner")
    publish.add_argument("--repo")
    visibility = publish.add_mutually_exclusive_group()
    visibility.add_argument("--visibility", choices=("private", "public"))
    visibility.add_argument("--private", action="store_true", help="create a private repository")
    visibility.add_argument("--public", action="store_true", help="create a public repository")
    publish.add_argument("--description")
    publish.add_argument("-m", "--message", help="initial commit message when needed")
    publish.add_argument("--push", action="store_true", help="push after creation")
    publish.add_argument("--yes", action="store_true", help="skip confirmation")
    publish.add_argument("--dry-run", action="store_true")
    publish.add_argument("--allow-sensitive", action="store_true")
    publish.set_defaults(func=command_publish)

    brief = sub.add_parser("brief", help="create and manage private build briefs")
    brief.add_argument("items", nargs="*", metavar="ARG")
    brief.add_argument("--title")
    brief.add_argument("--objective", default="")
    brief.add_argument("--no-open", action="store_true")
    brief.add_argument("--print-prompt", action="store_true")
    brief.set_defaults(func=command_brief)

    completion = sub.add_parser("completion", help="print shell completion")
    completion.add_argument("shell", nargs="?", choices=("bash", "zsh", "fish"))
    completion.set_defaults(func=command_completion)

    shell_init = sub.add_parser("shell-init", help="print shell integration")
    shell_init.add_argument("shell", nargs="?", choices=("bash", "zsh", "fish"))
    shell_init.set_defaults(func=command_shell_init)
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
        if not args.command:
            interactive()
        else:
            args.func(args)
        return 0
    except RepowrightError as exc:
        print(f"rw: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
