"""What the service remembers of its own: its projects and its settings. Creates, loads and finds projects."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, get_args

from . import formats
from .errors import NoProject, Refused
from .formats import Format
from .project import PROJECT_FILE, Project, Rule
from .shapes import Role
from .system import is_link
from .util import hold, read_json, write_json

ROLES: tuple[Role, ...] = tuple(role for role in get_args(Role) if role != "mixed")  # mixed: of several arguments
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 6281


def make_rules(raw: list[dict[str, Any]], form: Format) -> list[Rule]:
    rules = []
    for item in raw:
        args = item.get("args") or ("added",)
        if not isinstance(args, list | tuple):
            raise Refused(f"mark rule {item.get('macro')!r}: args is a list with one role per argument")
        bad = [a for a in args if a not in ROLES]
        if bad:
            raise Refused(f"mark rule {item.get('macro')!r}: unknown role {bad[0]!r}; use one of {ROLES}")
        macro = form.mark_name(str(item.get("macro", "")))
        rules.append(Rule(macro, tuple(args), str(item.get("label", ""))))
    return rules


def engine_of(form: Format, name: str) -> str:
    """The program that typesets a document; the usual one if none is named."""
    if name and name not in form.engines:
        raise Refused(f"unknown engine {name!r}; use one of {list(form.engines)}")
    return name or form.engines[0]


def refuse_links(pdir: Path) -> None:
    """Stet writes and deletes files in a project's folder, and a link in it would lead that somewhere else."""
    for folder in (pdir, pdir / "cache", pdir / "snapshots"):
        for entry in folder.iterdir() if folder.is_dir() else ():
            if is_link(entry):
                raise Refused(f"{entry} is a link; a review project must hold its own files")


def load_project(project_dir: str | Path) -> Project:
    pdir = Path(project_dir).expanduser().resolve()
    path = pdir / PROJECT_FILE
    if not path.is_file():
        raise NoProject(f"there is no review project in {pdir}")
    refuse_links(pdir)
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Refused(f"{path} is damaged: {exc}") from exc
    told = {"title": "", "source": "..", "engine": ""} | raw
    marks = raw.get("mark", [])
    if not all(isinstance(told.get(key), str) for key in ("title", "source", "root", "engine")):
        raise Refused(f"{path} is damaged: title, source, root and engine must be texts, and root must be there")
    if not isinstance(marks, list) or not all(isinstance(rule, dict) for rule in marks):
        raise Refused(f"{path} is damaged: each mark rule must be a table under [[mark]]")
    form = formats.for_file(told["root"])
    engine, rules = engine_of(form, told["engine"]), make_rules(marks, form)
    return Project(pdir, (pdir / told["source"]).resolve(), told["root"], engine, told["title"], rules)


def create_project(
    source_dir: str, root: str, title: str, engine: str, rules: list[dict[str, Any]], project_dir: str = ""
) -> str:
    """Write a new project (beside the document unless `project_dir` says otherwise) and list it; returns its slug."""
    source = Path(source_dir).expanduser().resolve()
    pdir = Path(project_dir).expanduser().resolve() if project_dir else source / ".review"
    if (pdir / PROJECT_FILE).exists():
        raise Refused(f"{pdir} already holds a review project")
    form = formats.for_file(root)
    if not (source / root).is_file():
        raise Refused(f"root file {root!r} not found under {source}")
    project = Project(pdir, source, root, engine_of(form, engine), title, make_rules(rules, form))
    project.save()
    return register(project)


def home() -> Path:
    return Path(os.environ.get("STET_HOME", "~/.stet")).expanduser()


def registry() -> dict[str, str]:
    return read_json(home() / "registry.json", {})


def register(project: Project) -> str:
    """Add a project to the list the service shows; returns its slug."""
    with hold(home() / ".lock"):
        known = registry()
        slug, n = project.slug, 1
        while known.get(slug, str(project.dir)) != str(project.dir):
            n += 1
            slug = f"{project.slug}-{n}"
        known[slug] = str(project.dir)
        write_json(home() / "registry.json", known)
    return slug


def settings() -> dict[str, Any]:
    """What the user chose for the service as a whole."""
    return read_json(home() / "settings.json", {})


def change_settings(**changes: Any) -> None:
    with hold(home() / ".lock"):
        write_json(home() / "settings.json", settings() | changes)


def agent_seen() -> str | None:
    """When an agent last sent a request, to the minute."""
    return read_json(home() / "agent.json", {}).get("seen")


def saw_agent(now: str) -> None:
    if now[:16] != (agent_seen() or "")[:16]:
        write_json(home() / "agent.json", {"seen": now})


def trusted(project: Project) -> bool:
    """Whether the user lets this document run its own latexmkrc. Kept with the service, not in the project, which can
    arrive together with a document from somebody else."""
    return str(project.dir) in settings().get("trusted", [])


def trust(project: Project) -> None:
    with hold(home() / ".lock"):
        change_settings(trusted=sorted({*settings().get("trusted", []), str(project.dir)}))


def resolve_project(ref: str) -> Project:
    """A project by its slug in the registry, or by the path of its directory."""
    known = registry()
    try:
        path = Path(known.get(ref, ref)).expanduser()
        there = (path / PROJECT_FILE).is_file()
    except (RuntimeError, ValueError):  # ~somebody who has no home here, or a name no file can have
        there = False
    if not there:
        raise NoProject(f"no review project {ref!r}; known: {sorted(known)}")
    return load_project(path)
