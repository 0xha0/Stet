"""The agent's operations. Each is an MCP tool and a command of the same name. A docstring is all the agent is told
about one: its arguments, what the result means and what to do about it. INSTRUCTIONS in server.py tells the order of
the work, and skill/stet/SKILL.md what takes judgement."""

from __future__ import annotations

from pathlib import Path
from types import FunctionType
from typing import Any

from . import config, formats, locales, service
from .config import resolve_project
from .errors import Refused
from .project import Project
from .shapes import Quoted


def list_projects() -> list[dict[str, Any]]:
    """Documents under review, with how many issues wait for the author and for you."""
    return [dict(document) for document in service.documents()]


def survey_document(source_dir: str, root: str = "main.tex") -> dict:
    """The files of a document, the macros it defines that look like markup, and how often each is used. `engines` can
    typeset it; `write_in` is the language to write to the author in. `suggested` is for a document without markup for
    changes: what to propose for its preamble, except packages it loads already, and the mark rules that go with it."""
    source = Path(source_dir).expanduser().resolve()
    form = formats.for_file(root)
    if not (source / root).is_file():
        raise Refused(f"root file {root!r} not found under {source}")
    found = form.survey(Project(source, source, root, form.engines[0]))
    return found | {"engines": list(form.engines), "write_in": locales.write_in()}


def init_project(
    source_dir: str, root: str, title: str, engine: str, rules: list[dict[str, Any]], project_dir: str = ""
) -> dict:
    """Create the review project of a document. `rules` describe how its author marks text: each is
    {"macro": name, "args": [role per brace argument], "label": text shown in the page}; roles are "added" (text
    only in the new version), "removed" (only in the old), "note" (a remark, no part of either), "skip". Without `args`
    the macro has one argument, "added". `engine` is one that survey_document lists, empty for the first. `project_dir`
    defaults to <source_dir>/.review; give another place to leave the document's folder untouched."""
    return {"project": config.create_project(source_dir, root, title, engine, rules, project_dir)}


def set_rules(project: str, rules: list[dict[str, Any]]) -> dict:
    """Replace a project's mark rules (same form as in init_project), then build again."""
    return service.set_rules(resolve_project(project), rules)


def build(project: str) -> dict:
    """Scan the sources, store a version if they changed, typeset and refresh the page. Call it once after a batch of
    edits and before the replies that describe them. It reports what to settle:
    - `unassigned`: marks no issue owns yet, each with a `key`. Give a new change to `open_issue`, a further mark of an
      existing change to `link_marks`.
    - `orphans`: a mark of an issue, or its quoted text (`macro` null), that is gone. Quoted text that was only reworded
      is followed and not listed. Hand the issue the new marks with `link_marks`, or the place its text went to with
      `requote`; if you deleted the text on purpose, `link_marks` with none. Until then the page shows the issue as
      lost, and a confirmed one comes back to the author.
    - `elsewhere`: passages you edited where no issue stands. If you edited one for an issue, `requote` that issue to
      all the places it is about now, or the author looks for the change where the issue was.
    - `guessed`: marks given to an issue only because they stand where its rewritten mark stood. Check each;
      `link_marks` corrects a wrong one.
    - `unplaced`: issues shown without a place, because TeX could not carry theirs: it lies in \\cite{..}, a listing or
      the like. `requote` with text beside it helps."""
    return service.build(resolve_project(project)) | {"write_in": locales.write_in()}


def reconcile(project: str) -> dict:
    """What the last build left to settle, as `build` reports it."""
    return service.reconcile(resolve_project(project))


def inbox(project: str) -> dict:
    """`issues` waiting for you, and `write_in`, the language to reply in. An issue has the author's latest round, the
    verdict, and the file and line of the text. Verdicts:
    - fix: edit as they wrote.
    - pick: carry out the option in the last entry's `pick`, with what they added.
    - talk: answer, do not edit.
    - ok: they accept the text as it stands and wrote something more. Do it, or just answer it; without a new version
      your reply closes the issue.
    An issue with a `box` is a comment the author drew on a page: `text_now` is the source text under it. If that text
    could not be told, start at the file and line."""
    return {"write_in": locales.write_in(), "issues": service.inbox(resolve_project(project))}


def get_issue(project: str, issue: int) -> dict:
    """One issue in full: every round, where it stands, its text before and after the change."""
    return service.get_issue(resolve_project(project), issue)


def reply(project: str, issue: int, text: str, ask: dict[str, Any] | None = None) -> dict:
    """Add your reply to an issue; it becomes a new entry and hands the issue back to the author. Without `ask` it says
    the edit is made, or that none is needed. When you have not edited yet and the author must decide, pass `ask` =
    {"question": one short question, "options": 2 to 4 of {"label": a few words naming the outcome, "detail": what it
    costs or gains, a few words, "recommended": true on one at most, "closes": true if nothing is left to do once it is
    chosen, such as keeping the text}}. The page shows the options as buttons under your text, so do not repeat them in
    it; a box for the author's own words is always there."""
    return service.reply(resolve_project(project), issue, text, ask)


def open_issue(
    project: str,
    title: str,
    text: str,
    kind: str = "change",
    source: str = "",
    marks: list[str] | None = None,
    file: str = "",
    quote: str = "",
    before: str = "",
    ask: dict[str, Any] | None = None,
) -> dict:
    """Open an issue. For a change shown by markup: kind "change", `marks` = keys of its marks from build, `text`
    = why. For a change made without markup: `file` and `quote` = the new text as it stands in the source,
    `before` = the text it replaced. For a remark on the author's text: kind "comment", `file` and `quote`.
    A quote must stand in its file exactly once. `source` says where the issue comes from (a reviewer comment
    id, "self-check", ...). To propose an edit you have not made, use kind "comment" and `ask` (as in reply)."""
    where = {"marks": marks, "file": file, "quote": quote, "before": before}
    proj = resolve_project(project)
    return {"issue": service.open_issue(proj, "agent", title, text, kind=kind, source=source, ask=ask, **where)}


def link_marks(project: str, issue: int, marks: list[str]) -> dict:
    """Hand marks (keys from build) to an existing issue: new marks of its change, or the rewritten form of a mark
    the build lists under `orphans`. Also drops that issue's orphaned rows; pass an empty list to do only that
    (the marked text was deleted)."""
    service.link(resolve_project(project), issue, marks)
    return {"issue": issue, "linked": len(marks)}


def requote(project: str, issue: int, places: list[Quoted]) -> dict:
    """Point an issue at the text it is about now, in place of the text it was opened on: `places` = one or more of
    {"file", "quote"}, each quote standing in its file exactly once; a quote may run over several paragraphs. Needed
    when your edit for the issue is not, or not only, where the issue stands: in another section, or in several places.
    Name every place, also the old one if it still counts. Call it after the edit and before `build`, to save one."""
    service.requote(resolve_project(project), issue, places)
    return {"issue": issue, "places": len(places)}


def resolve_marks(project: str, issue: int, keep: str) -> dict:
    """Edit the document's own files: take an issue's marks out, leaving the new text (keep="added", after the
    author confirmed the change) or the old text (keep="removed", after the author rejected it). Only when the
    author's verdict asks for it. Build afterwards."""
    return service.resolve_marks(resolve_project(project), issue, keep)


def status(project: str) -> dict:
    """Counts by whose turn it is, when the page was built, and whether the sources changed since."""
    return service.status(resolve_project(project))


def diff_versions(project: str, old: int, new: int, file: str = "") -> str:
    """Unified diff of the sources between two built versions, of one file or of all."""
    return service.diff_versions(resolve_project(project), old, new, file)


TOOLS: list[FunctionType] = [
    list_projects,
    survey_document,
    init_project,
    set_rules,
    build,
    reconcile,
    inbox,
    get_issue,
    reply,
]
TOOLS += [open_issue, link_marks, requote, resolve_marks, status, diff_versions]
