"""What the page, the agent's tools and the command line all do to a review project."""

from __future__ import annotations

import difflib
import functools
import logging
import re
import time
from collections.abc import Callable
from typing import Any, Concatenate, ParamSpec, TypeVar

from . import build as builder
from . import config, handover, matching, passages, pdf, store
from .build import format_of, scan_project
from .errors import Refused
from .marks import Mark, splice
from .project import Project
from .shapes import (
    Actor,
    Box,
    BuildData,
    DocumentEntry,
    DrawnBox,
    Issue,
    MarkRect,
    Placement,
    Progress,
    Quoted,
    Side,
    Span,
    Thread,
    Turn,
    View,
)
from .util import encoding_of, write_file

log = logging.getLogger(__name__)
P = ParamSpec("P")
R = TypeVar("R")
PAGE_KEYS = ("rects", "badges", "lines", "draft", "box", "verdict")  # parts of an issue only the page needs


def changes(fn: Callable[Concatenate[Project, P], R]) -> Callable[Concatenate[Project, P], R]:
    """An operation that changes the project: one at a time, also across processes."""

    @functools.wraps(fn)
    def run(project: Project, *args: P.args, **kwargs: P.kwargs) -> R:
        with store.locked(project):
            return fn(project, *args, **kwargs)

    return run


def _owned(
    project: Project,
) -> tuple[dict[str, str], list[Mark], list[Span], dict[int, int], list[tuple[Span, int]]]:
    """The sources, their marks, the stored spans, and which mark belongs to which issue right now."""
    texts, marks = scan_project(project)
    spans = store.read_spans(project)
    owner, orphans, _ = matching.assign(marks, texts, spans)
    return texts, marks, spans, owner, orphans


def _placed(data: BuildData | None, n: int) -> Placement | None:
    """Where the last build saw an issue."""
    return data["issues"].get(str(n)) if data else None


def _revs(data: BuildData | None) -> dict[int, str]:
    return {int(n): place["rev"] for n, place in data["issues"].items()} if data else {}


# ---- reading ----


def reconcile(project: Project, data: BuildData | None = None) -> dict[str, Any]:
    """What a build leaves for the agent: marks no issue owns, marks and quotes that are gone, marks matched to an issue
    by place alone (their text was rewritten: check them), issues whose quote could not be typeset, and, while an issue
    waits for the agent, edits where none stands."""
    data = data or builder.read_data(project)
    if data is None:
        return {"unassigned": [], "orphans": [], "guessed": [], "unplaced": [], "elsewhere": []}
    unassigned = [{k: v for k, v in mark.items() if k != "rects"} for mark in data["unassigned"]]
    rest = {key: data[key] for key in ("orphans", "guessed", "unplaced")}
    return {"unassigned": unassigned} | rest | {"elsewhere": data.get("elsewhere", [])}


def _in_reading_order(issues: list[Issue]) -> list[Issue]:
    """By page, then box of text (a column), then height on the page; issues without a place come last. A box the author
    drew counts to the column it covers most of, as far as other issues tell where the columns are."""
    columns: dict[int, set[tuple[float, float]]] = {}
    for rect in (rect for issue in issues for rect in issue["rects"] if rect["k"] != "box"):
        columns.setdefault(rect["p"], set()).add((rect["lo"], rect["hi"]))

    def column(rect: MarkRect) -> float:
        if rect["k"] != "box":
            return rect["lo"]
        shared = [(min(rect["hi"], hi) - max(rect["lo"], lo), lo) for lo, hi in columns.get(rect["p"], ())]
        return max(((width, lo) for width, lo in shared if width > 0), default=(0, rect["lo"]))[1]

    def order(issue: Issue) -> tuple[int, float, float, int]:
        if not issue["rects"]:
            return issue["page"] or 10**6, 0, 0, issue["n"]
        first = issue["rects"][0]
        return issue["page"], round(column(first), 2), first["y"], issue["n"]

    return sorted(issues, key=order)


def _unbuilt(issue: Thread, data: BuildData) -> Placement:
    """Place of an issue the shown build does not know yet."""
    place = builder.box_place(issue)
    builder.place_badges([place], data["page_w"], data["page_h"])
    return place


def view(project: Project) -> View:
    """Everything the page shows: issues with their rounds, where they stand, and the marks no issue owns."""
    data = builder.read_data(project)
    events = store.latest(project)
    if data is None:
        return {
            "title": project.title,
            "built": False,
            "built_at": None,
            "events": events,
            "issues": [],
            "unassigned": [],
            "pages": [],
        }
    drafts = store.read_drafts(project)
    issues: list[Issue] = [
        {**issue, **(_placed(data, n) or _unbuilt(issue, data)), "draft": drafts.get(str(n), "")}
        for n, issue in store.issues(project, _revs(data)).items()
    ]
    return {
        "title": project.title,
        "built": True,
        "built_at": data["built_at"],
        "events": events,
        "issues": _in_reading_order(issues),
        "unassigned": data["unassigned"],
        "pages": data["pages"],
        "viewer": format_of(project).viewer,
        "version": data["version"],
        "pdf_sha": data["pdf_sha"],
        "page_w": data["page_w"],
        "page_h": data["page_h"],
        "photos": data["photos"],
        "dpi": [pdf.DPI, *pdf.sharper(data)],
    }


def meta(project: Project) -> Progress:
    """When the document was built, whether the sources moved on, how long the log is."""
    data = builder.read_data(project)
    return {
        "built_at": data["built_at"] if data else None,
        "stale": data is not None and builder.is_stale(project, data),
        "events": store.latest(project),
    }


def counts(project: Project) -> dict[Turn, int]:
    return _tally(project, builder.read_data(project))


def _tally(project: Project, data: BuildData | None) -> dict[Turn, int]:
    tally: dict[Turn, int] = {"user": 0, "agent": 0, "hold": 0, "closed": 0}
    for issue in store.issues(project, _revs(data)).values():
        tally[issue["turn"]] += 1
    return tally


def documents(*, covers: bool = False) -> list[DocumentEntry]:
    """Every document under review; one that cannot be read has the reason in place of its title and counts. `covers`:
    with its first page and when it was typeset, for the home page."""
    out: list[DocumentEntry] = []
    for slug, path in config.registry().items():
        try:
            project = config.load_project(path)
            data = builder.read_data(project)
            entry: DocumentEntry = {"project": slug, "title": project.title, "source": str(project.source)}
            out.append({**entry, **_tally(project, data), **(_cover(data) if covers else {})})
        except (OSError, Refused) as exc:
            out.append({"project": slug, "error": str(exc)})
    return out


def status(project: Project) -> dict[str, Any]:
    return {**counts(project), **meta(project)}


def _cover(data: BuildData | None) -> dict[str, Any]:
    if data is None:
        return {"built_at": None}
    return {
        "built_at": data["built_at"],
        "version": data["version"],
        "pdf_sha": data["pdf_sha"],
        "page_w": data["page_w"],
        "page_h": data["page_h"],
        "cover": data["pages"][0],
    }


def _built_issues(project: Project) -> list[Issue]:
    """The issues with their places. Without a build they have none, which must not read as if there were no issues."""
    shown = view(project)
    if not shown["built"] and store.issues(project):
        raise Refused("the document has to be built first: call `build`")
    return shown["issues"]


def get_issue(project: Project, n: int) -> dict[str, Any]:
    found = next((issue for issue in _built_issues(project) if issue["n"] == n), None)
    if found is None:
        raise Refused(f"no issue #{n}")
    return {k: v for k, v in found.items() if k not in PAGE_KEYS}


def inbox(project: Project) -> list[dict[str, Any]]:
    """Issues waiting for the agent, each with its place in the source and its current round. The agent knows of them
    from now on."""
    known = store.latest(project)
    waiting = [
        {
            "n": issue["n"],
            "title": issue["title"],
            "source": issue["source"],
            "kind": issue["kind"],
            "file": issue["file"],
            "line": issue["line"],
            "decision": issue["decision"],
            "lost": issue["lost"],
            "text_now": issue["after"],
            "earlier_rounds": issue["rounds"] - 1,
            "round": [entry for entry in issue["entries"] if entry["round"] == issue["rounds"]],
        }
        for issue in _built_issues(project)
        if issue["turn"] == "agent"
    ]
    handover.take(project, known)
    return waiting


def _hunks_at(diff: list[str], lines: list[tuple[int, int]]) -> list[str]:
    """The hunks of a file's unified diff that touch one of the given ranges of lines of the new file."""
    kept, touches = [], False
    for row in diff:
        if m := re.match(r"@@ .*\+(\d+)(?:,(\d+))? @@", row):
            first = int(m.group(1))
            last = first + int(m.group(2) or 1) - 1
            touches = any(first <= hi and lo <= last for lo, hi in lines)
        if touches:
            kept.append(row)
    return kept


def diff_versions(project: Project, a: int, b: int, file: str = "", issue: int = 0) -> str:
    """Unified diff of the sources between two built versions, of one file or of all. With an issue, only what
    changed at the lines it stands on, where `b` is the version built last."""
    place = _placed(builder.read_data(project), issue)
    placed = place["lines"] if place else []
    index = {v["version"]: v for v in builder.versions(project)}
    if a not in index or b not in index:
        raise Refused(f"versions run from 1 to {len(index)}")
    out = []
    were, are = index[a]["files"], index[b]["files"]
    for rel in sorted({*were, *are}):
        lines = [(lo, hi) for at, lo, hi in placed if at == rel]
        if file not in ("", rel) or were.get(rel) == are.get(rel) or (issue and not lines):
            continue
        old, new = ((builder.kept_text(project, files.get(rel, "")) or "").splitlines() for files in (were, are))
        diff = list(difflib.unified_diff(old, new, f"{rel}@v{a}", f"{rel}@v{b}", lineterm="", n=1))
        out += _hunks_at(diff, lines) if issue else diff
    return "\n".join(out)


# ---- changing ----


def build(project: Project) -> dict[str, Any]:
    """Rebuild the page data; returns what the agent has to reconcile. The project stays open to every change
    meanwhile: the page shows the text and the issues as they were when the build began."""
    began = time.monotonic()
    data = builder.build(project)
    took = time.monotonic() - began
    log.info("built %s: version %d, %d pages, %.1f s", project.slug, data["version"], len(data["pages"]), took)
    placed = sum(bool(place["rects"]) for place in data["issues"].values())
    return {"version": data["version"], "pages": len(data["pages"]), "issues_placed": placed} | reconcile(project, data)


@changes
def set_rules(project: Project, rules: list[dict[str, Any]]) -> dict[str, Any]:
    project.rules = config.make_rules(rules, format_of(project))
    project.save()
    return {"rules": len(project.rules)}


@changes
def post(
    project: Project,
    n: int,
    actor: Actor,
    text: str,
    decision: str | None = None,
    *,
    pick: str = "",
    ask: dict[str, Any] | None = None,
    seen: tuple[int, str] | None = None,
) -> dict[str, Any]:
    """Add a reply, stamped with the version it is about and the text the issue has in that. `seen`: the two, from a
    page that may show an older build than the last one."""
    data = builder.read_data(project)
    place = _placed(data, n)
    version, rev = seen or (data["version"] if data else 0, place["rev"] if place else "")
    entry = store.post(project, n, actor, text, decision=decision, pick=pick, ask=ask, version=version, rev=rev)
    if actor == "user":
        store.save_draft(project, n, "")
    return entry


def reply(project: Project, n: int, text: str, ask: dict[str, Any] | None = None) -> dict[str, Any]:
    """The agent's reply; notes when the author asked for an edit and the issue does not show one."""
    entry = post(project, n, "agent", text, ask=ask)
    verdict = store.find(project, n)["verdict"]
    if ask or not verdict or verdict["decision"] not in ("fix", "pick") or store.accepts(verdict):
        return entry
    if entry["version"] <= verdict["version"]:
        note = "No version was built since the author asked for an edit. If this reply is a proposal, reply with `ask`."
        return entry | {"note": note}
    if diff_versions(project, verdict["version"], entry["version"], issue=n):
        return entry
    note = "Nothing changed where this issue stands. If you edited another place for it, `requote` it there and build."
    return entry | {"note": note}


def _quote_row(project: Project, texts: dict[str, str], n: int, file: str, quote: str) -> Span:
    if file not in texts or not quote or texts[file].count(quote) != 1:
        found = texts[file].count(quote) if file in texts else "no such file"
        raise Refused(f"the quote must stand exactly once in {file!r} (found: {found})")
    start = texts[file].index(quote)
    return _row(project, n, file, texts[file], (start, start + len(quote)))


def _row(project: Project, n: int, file: str, text: str, place: tuple[int, int]) -> Span:
    builder.keep_text(project, text)  # the next build follows the quote from there
    return passages.quote_row(n, file, text, place)


@changes
def open_issue(
    project: Project,
    actor: Actor,
    title: str,
    text: str = "",
    *,
    kind: str = "change",
    source: str = "",
    marks: list[str] | None = None,
    file: str = "",
    quote: str = "",
    before: str = "",
    ask: dict[str, Any] | None = None,
) -> int:
    """Open an issue on marks of the document (by key), or on a quoted span of one source file; `before` is
    the text a change without markup replaced."""
    if ask is not None:
        if not text.strip():
            raise Refused("an issue that asks needs some text")
        store.make_ask(ask)  # refused before anything is written
    if marks:
        _marks_by_key(scan_project(project)[1], marks)
    row = _quote_row(project, format_of(project).read(project), 0, file, quote) if quote else None
    n = store.open_issue(project, actor, kind, title, source=source, before=before)
    if marks:
        link(project, n, marks)
    if row:
        store.write_spans(project, [*store.read_spans(project), {**row, "issue": n}])
    if text.strip():
        post(project, n, actor, text, ask=ask)
    return n


def _marks_by_key(marks: list[Mark], keys: list[str]) -> list[Mark]:
    by_key = {m.key: m for m in marks}
    missing = [k for k in keys if k not in by_key]
    if missing:
        raise Refused(f"no mark {missing[0]!r} in the current sources; build and reconcile again")
    return [by_key[k] for k in keys]


@changes
def link(project: Project, n: int, keys: list[str]) -> None:
    """Hand marks (keys of the current sources) to an issue. Marks and quotes of it that are gone are settled with that:
    the new marks take their place, or, without any, the issue stands where its text was."""
    store.find(project, n)
    texts, marks, spans, owner, orphans = _owned(project)
    owner.update({m.index: n for m in _marks_by_key(marks, keys)})
    quotes: list[Span] = []
    for row in store.quotes(spans):
        if row["issue"] != n or not row.get("gone"):
            quotes.append(row)
        elif not keys:
            quotes.append(passages.settled(row))
    kept = [(row, behind) for row, behind in orphans if row["issue"] != n]
    store.save_spans(project, marks, texts, owner, kept, quotes)


@changes
def requote(project: Project, n: int, places: list[Quoted]) -> None:
    """Point an issue at one or more spans of source text, in place of the quotes it had."""
    store.find(project, n)
    if not places:
        raise Refused("name at least one place: {file, quote}")
    texts = format_of(project).read(project)
    rows = [_quote_row(project, texts, n, place.get("file", ""), place.get("quote", "")) for place in places]
    store.write_spans(project, [*store.without_quotes(store.read_spans(project), n), *rows])


def _without_marks(project: Project, rel: str, text: str, which: list[int], side: Side) -> bytes:
    """A file of the document with some of its marks resolved, told by their position among its marks. Every other byte
    stays: line ends, and an encoding other than UTF-8. `text` is what was read of it."""
    content = (project.source / rel).read_bytes()
    encoding = encoding_of(content)
    exact = content.decode(encoding)
    if exact.split() != text.split():
        raise Refused(f"{rel} was changed at this moment; try again")
    lines = re.sub(r"\r(?!\n)", "\n", exact)  # an old line end, too, ends a comment; every place stays the same
    marks = format_of(project).marks(lines, project.rules, rel)
    return splice(exact, [marks[i] for i in which], side).encode(encoding)


@changes
def resolve_marks(project: Project, n: int, keep: str) -> dict[str, Any]:
    """Write an issue's marks out of the document's own files: keep="added" leaves the new text unmarked,
    keep="removed" puts the old text back. The issue stays, as quotes of the text that is left."""
    if keep not in ("added", "removed"):
        raise Refused('keep must be "added" or "removed"')
    side: Side = "added" if keep == "added" else "removed"
    texts, marks, spans, owner, _ = _owned(project)
    own = [m for m in marks if owner.get(m.index) == n]
    if not own:
        raise Refused(f"issue #{n} owns no marks in the current sources")
    before, after = builder.issue_text(texts, own, project)
    rows: list[Span] = []
    contents: dict[str, bytes] = {}
    for rel in dict.fromkeys(m.file for m in own):
        there = [m for m in marks if m.file == rel]
        which = [i for i, m in enumerate(there) if owner.get(m.index) == n]
        in_file = [there[i] for i in which]
        contents[rel] = _without_marks(project, rel, texts[rel], which, side)
        text, shift = splice(texts[rel], in_file, side), 0
        for mark in in_file:  # each mark becomes a quote of what it leaves, or of what follows if it leaves nothing
            kept, at = mark.text(texts[rel], side), mark.start - shift
            shift += mark.end - mark.start - len(kept)
            row = _row(project, n, rel, text, (at, at + len(kept)))
            if kept.strip():
                rows.append(row)
            elif text[at:].strip():
                rows.append(passages.point_row(passages.settled(row), text, at))
    for rel, content in contents.items():
        write_file((project.source / rel).resolve(), content)
    store.write_spans(project, [r for r in spans if not (r.get("macro") and r["issue"] == n)] + rows)
    data = builder.read_data(project)
    event = {
        "type": "resolved",
        "actor": "agent",
        "issue": n,
        "keep": keep,
        "before": before if keep == "added" else after,
        "version": data["version"] if data else 0,
    }
    store.append_event(project, event)
    return {"issue": n, "files": sorted({m.file for m in own}), "marks_resolved": len(own)}


def note(project: Project, drawn: DrawnBox, pdf_sha: str = "") -> int:
    """The author drew a box on a page: open a comment on what stands inside it. The comment is tied to the
    source text that was printed there, so it moves with the text; if that text cannot be told, the comment is
    tied to the box alone. `pdf_sha`: the PDF whose pages the author sees,
    if that may be the one before the last."""
    data = builder.read_data(project)
    if data is None:
        raise Refused("the document has not been built yet")
    shown = pdf.rendered_pdf(project, pdf_sha or data["pdf_sha"])
    there = 1 <= drawn["page"] <= len(data["pages"])
    if not shown.is_file() or (not there and pdf_sha not in ("", data["pdf_sha"])):
        raise Refused("the pages have changed; draw the box again on the new ones")
    if not there:
        raise Refused(f"the document has no page {drawn['page']}")
    return _comment_on(project, drawn, *builder.read_box(project, shown, data, drawn))


@changes
def _comment_on(project: Project, drawn: DrawnBox, text: str, file: str, line: int) -> int:
    form = format_of(project)
    texts = form.read(project)
    span = form.source_span(texts.get(file, ""), line, text)
    text = (span and span[1]) or text
    title = text if len(text) <= 60 else text[:60].rsplit(" ", 1)[0] + "…"
    box: Box = {**drawn, "text": text, "file": file, "line": line}
    n = store.open_issue(project, "user", "comment", title or f"p.{drawn['page']}", box=box)
    if span:
        row = _row(project, n, file, texts[file], span[0])
        store.write_spans(project, [*store.read_spans(project), row])
    return n


@changes
def retract(project: Project, n: int) -> None:
    """Take back the author's latest reply; its text goes back to the draft, before what was begun since."""
    text, begun = store.retract(project, n), store.read_drafts(project).get(str(n))
    store.save_draft(project, n, "\n\n".join(filter(None, [text, begun])))


@changes
def withdraw(project: Project, n: int) -> None:
    """Drop an issue nobody has written in yet."""
    if store.find(project, n)["entries"]:
        raise Refused(f"issue #{n} already has replies")
    store.write_spans(project, store.without_quotes(store.read_spans(project), n))
    store.append_event(project, {"type": "withdraw", "actor": "user", "issue": n})
