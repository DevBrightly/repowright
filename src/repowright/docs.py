from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from repowright.config import Config
from repowright.discovery import slugify
from repowright.models import Project, RepowrightError
from repowright.platform import open_editor, open_path
from repowright.process import run


def open_project_docs(project: Project, config: Config) -> Path:
    docs = project.path / "docs"
    if not docs.exists():
        raise RepowrightError(
            f"No docs directory exists for {project.name}. "
            "Create project/docs or initialize it with the optional devdocs tool."
        )
    open_path(docs.resolve() if docs.is_symlink() else docs, config)
    return docs


def ensure_private_docs(project: Project, config: Config) -> Path:
    docs = project.path / "docs"
    if docs.exists():
        return docs.resolve() if docs.is_symlink() else docs
    devdocs = shutil.which("devdocs")
    if not devdocs:
        raise RepowrightError(
            "Private build briefs require the optional devdocs tool. "
            "Create project/docs manually or install devdocs."
        )
    owner = config.docs_owner
    if not owner:
        raise RepowrightError("Set docs.owner in the RepoWright config before creating private docs.")
    result = run(
        [devdocs, "init", "--owner", owner, "--project", project.name],
        cwd=project.path,
        timeout=120,
    )
    if result.returncode != 0 or not docs.exists():
        raise RepowrightError(result.stderr.strip() or "Could not connect private project docs.")
    return docs.resolve() if docs.is_symlink() else docs


def brief_path(project: Project, topic: str, config: Config, *, completed: bool = False) -> Path:
    folder = ensure_private_docs(project, config) / "builds"
    if completed:
        folder /= "completed"
    return folder / f"{slugify(topic)}.md"


def brief_template(project: Project, topic: str, config: Config, title: str, objective: str) -> str:
    path = brief_path(project, topic, config)
    return f"""# {title}

Status: ready
Project: {project.title}
Created: {date.today().isoformat()}

## Objective

{objective or "Describe the outcome this build should create."}

## Why This Matters

Explain the user problem or opportunity behind this work.

## Agreed Experience

- Add the behaviours and user experience already agreed upon.

## Constraints

- Inspect the existing project before editing.
- Preserve established conventions unless this brief explicitly changes them.
- Keep private notes outside the public repository.
- Do not publish, push, or merge without explicit approval.

## Definition of Done

- The objective above is demonstrably complete.
- Existing related behaviour still works.
- Relevant verification passes.
- The changes are ready for human review.

## Starting Prompt for a New Chat

Work on **{title}** in `{project.path}`. Read this entire build brief first:
`{path}`

Inspect the existing project before editing. Follow the agreed experience, constraints,
and definition of done. Keep this brief updated with material decisions and progress.
"""


def list_briefs(config: Config, project: Project | None = None) -> list[tuple[str, str, str]]:
    if project:
        bases = [(project.name, project.path / "docs" / "builds")]
    else:
        bases = [
            (path.parent.name, path)
            for path in config.docs_root.glob("*/*/builds")
            if path.is_dir()
        ]
    rows: list[tuple[str, str, str]] = []
    for project_name, builds in bases:
        if not builds.is_dir():
            continue
        rows.extend((project_name, path.stem, "ready") for path in builds.glob("*.md"))
        completed = builds / "completed"
        if completed.is_dir():
            rows.extend((project_name, path.stem, "completed") for path in completed.glob("*.md"))
    return sorted(rows)


def create_brief(
    project: Project,
    topic: str,
    config: Config,
    *,
    title: str | None = None,
    objective: str = "",
    no_open: bool = False,
    print_prompt: bool = False,
) -> Path:
    slug = slugify(topic)
    path = brief_path(project, slug, config)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            brief_template(
                project,
                slug,
                config,
                title or slug.replace("-", " ").title(),
                objective,
            )
        )
    if print_prompt:
        marker = "## Starting Prompt for a New Chat"
        content = path.read_text()
        print(content.split(marker, 1)[1].strip() if marker in content else content)
    elif not no_open:
        open_editor(
            Project(name=path.stem, path=path, title=path.stem, kind="file"),
            config,
        )
    return path


def complete_brief(project: Project, topic: str, config: Config) -> Path:
    source = brief_path(project, topic, config)
    if not source.is_file():
        raise RepowrightError(f"Build brief does not exist: {source}")
    destination = brief_path(project, topic, config, completed=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise RepowrightError(f"Completed brief already exists: {destination}")
    source.write_text(source.read_text().replace("Status: ready", "Status: completed", 1))
    source.rename(destination)
    return destination
