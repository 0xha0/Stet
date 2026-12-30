"""One build of a document: read it, store a version, have its format typeset it, and tell where every issue stands."""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from . import formats, matching, passages, store
from .config import load_project, trusted
from .errors import BuildError
from .formats import Format, Place, Typeset
from .marks import Mark, line_of, resolve
from .pdf import box_text, photographs, render_pages, rendered, rendered_pdf
from .project import Project
from .shapes import (
    Badge,
    Box,
    BuildData,
    DrawnBox,
    Guess,
    LooseMark,
    MarkRect,
    Passage,
    Placement,
    RectKind,
    Span,
    Thread,
    Version,
)
from .util import read_json, sha1, write_file, write_json

LAYOUT = 2  # of data.json and the folders beside it; count up when a build of before could not be read
EXCERPT = 300  # letters of a mark that a report quotes

# ---- versions: one snapshot of the sources for every distinct state that was built ----


def source_sha(texts: dict[str, str]) -> str:
    return sha1("\n".join(f"{rel} {sha1(text)}" for rel, text in sorted(texts.items())))


def versions(project: Project) -> list[Version]:
    return read_json(project.dir / "snapshots" / "index.json", [])


def snapshot(project: Project, texts: dict[str, str]) -> int:
    """Store the sources if they differ from the last snapshot; return the version number they have."""
    index, sha = versions(project), source_sha(texts)
    if index and index[-1]["sha"] == sha:
        return index[-1]["version"]
    files = {rel: keep_text(project, text) for rel, text in texts.items()}
    index.append({"version": len(index) + 1, "ts": store.now(), "sha": sha, "files": files})
    write_json(project.dir / "snapshots" / "index.json", index)
    return index[-1]["version"]


def keep_text(project: Project, text: str) -> str:
    """Store the text of a source file; return the name it is found by."""
    name = sha1(text)
    blob = project.dir / "snapshots" / "blobs" / name
    if not blob.exists():
        write_file(blob, text.encode("utf-8"))
    return name


def kept_text(project: Project, name: str) -> str | None:
    blob = project.dir / "snapshots" / "blobs" / name
    return blob.read_text(encoding="utf-8") if name and blob.exists() else None


# ---- the document as its author wrote it ----


def format_of(project: Project) -> Format:
    return formats.for_file(project.root)


def scan_project(project: Project) -> tuple[dict[str, str], list[Mark]]:
    """Source text of every file and all marks of the document, numbered in reading order."""
    form = format_of(project)
    texts = form.read(project)
    marks = [mark for rel, text in texts.items() for mark in form.marks(text, project.rules, rel)]
    for index, mark in enumerate(marks):
        mark.index = index
    return texts, marks


def follow_quotes(
    project: Project, texts: dict[str, str], quotes: list[Span], issues: dict[int, Thread]
) -> tuple[list[Span], dict[int, Place]]:
    """The quotes as they read in the sources now, and where each stands, by its position. A quote is followed from the
    text its row was written for. One that the agent is working on takes in what was added beside it."""
    last = next((v["files"] for v in versions(project)[-1:]), {})  # for rows of earlier releases, which do not name it
    working = {n for n, issue in issues.items() if issue["turn"] == "agent"}
    prose = format_of(project).prose
    edits: dict[tuple[str, str], passages.Edit | None] = {}
    rows, found = [], {}
    for i, row in enumerate(quotes):
        rel = row["file"]
        if rel not in texts:
            rows.append(passages.lost(row))
            continue
        of = row.get("of") or last.get(rel, "")
        if (rel, of) not in edits:
            old = kept_text(project, of)
            edits[rel, of] = None if old is None else passages.Edit(old, texts[rel], prose)
        row, (start, end) = passages.find(texts[rel], row, edits[rel, of], grow=row["issue"] in working)
        rows.append(row)
        found[i] = rel, start, end
    return rows, found


# ---- where things stand on the pages ----


def box_rects(box: Box | None) -> list[MarkRect]:
    """The rectangle of a box the author drew."""
    if not box:
        return []
    x, y, w, h = box["x"], box["y"], box["w"], box["h"]
    return [{"p": box["page"], "x": x, "y": y, "w": w, "h": h, "k": "box", "lo": x, "hi": x + w}]


def first_page(rects: list[MarkRect]) -> int:
    return min((rect["p"] for rect in rects), default=0)


def box_place(issue: Thread) -> Placement:
    """Where an issue without marks and quotes stands: at the box it was drawn with, if any."""
    box, rects = issue["box"], box_rects(issue["box"])
    return {
        "file": box["file"] if box else "",
        "line": box["line"] if box else 0,
        "lines": [],
        "rects": rects,
        "badges": [],
        "page": first_page(rects),
        "before": issue["before"],
        "after": box["text"] if box else "",
        "rev": "",
        "lost": False,
    }


def place_badges(places: Iterable[Placement], page_w: float, page_h: float) -> None:
    """Give every issue one number badge per page, beside the box of text its first line there lies in: to its
    left, or to its right for a box in the right part of the page. Badges that would lie on one another stand side by
    side. Sizes in points."""
    step_x, near_y, gap = 15.0 / page_w, 11.0 / page_h, 9.0 / page_w
    slots: dict[tuple[int, int, float], list[tuple[float, Badge]]] = {}
    for place in places:
        for page in sorted({rect["p"] for rect in place["rects"]}):
            first = next(rect for rect in place["rects"] if rect["p"] == page)
            side, edge = (1, first["hi"]) if first["lo"] > 0.4 else (-1, first["lo"])
            badge: Badge = {"p": page, "x": 0, "y": first["y"] + min(first["h"], 12.0 / page_h) / 2}
            place["badges"].append(badge)
            slots.setdefault((page, side, round(edge, 2)), []).append((edge, badge))
    for (_, side, _), group in slots.items():
        group.sort(key=lambda pair: pair[1]["y"])
        columns: list[int] = []
        for i, (edge, badge) in enumerate(group):
            taken = {columns[j] for j in range(i) if abs(group[j][1]["y"] - badge["y"]) < near_y}
            columns.append(next(col for col in range(len(group)) if col not in taken))
            badge["x"] = edge + side * (gap + columns[i] * step_x)


def issue_text(texts: dict[str, str], own: list[Mark], project: Project) -> tuple[str, str]:
    """An issue's text before and after its change: the source lines its marks cover, resolved both ways."""
    before, after = [], []
    for rel in dict.fromkeys(m.file for m in own):
        lines = texts[rel].split("\n")
        covered = sorted({ln for m in own if m.file == rel for ln in range(m.line, m.end_line + 1)})
        snippet = "\n".join(lines[ln - 1].strip() for ln in covered)
        found = format_of(project).marks(snippet, project.rules)
        before.append(resolve(snippet, found, "removed"))
        after.append(resolve(snippet, found, "added"))
    return "\n".join(before), "\n".join(after)


@dataclass
class Scan:
    """The project as it was when a build began, which is what the build shows. Changes made since then are in
    the project's files and wait there for the next build."""

    version: int
    texts: dict[str, str]
    marks: list[Mark]
    owner: dict[int, int]  # index of a mark -> its issue
    orphans: list[Span]
    guessed: list[int]
    quotes: list[Span]
    found: dict[int, Place]  # position in `quotes` -> its place in the texts; where it was, for a text that is gone
    issues: dict[int, Thread]

    def marks_of(self, n: int) -> list[Mark]:
        return [m for m in self.marks if self.owner.get(m.index) == n]

    def quotes_of(self, n: int) -> list[int]:
        """The positions of an issue's quotes."""
        return [i for i, row in enumerate(self.quotes) if row["issue"] == n]

    @property
    def gone(self) -> list[Span]:
        """The marks and quotes whose text is not in the document any more."""
        return self.orphans + [row for row in self.quotes if row.get("gone")]

    def lost(self, n: int) -> bool:
        """Whether some of the text of an issue is gone."""
        return any(row["issue"] == n for row in self.gone)

    def issue_of(self, span: str) -> int | None:
        """The issue of a span as `Typeset` names it."""
        at = int(span[1:])
        return self.owner.get(at) if span.startswith("m") else self.quotes[at]["issue"]

    def reads(self, n: int) -> str:
        """The text of an issue in the new version, in the order of the document."""
        files = list(self.texts)
        parts = [(files.index(m.file), m.start, m.text(self.texts[m.file], "added")) for m in self.marks_of(n)]
        for i in self.quotes_of(n):
            if i in self.found:
                rel, start, _ = self.found[i]
                parts.append((files.index(rel), start, self.quotes[i]["text"]))
        return "".join(text for _, _, text in sorted(parts))


def scan_for_build(project: Project) -> Scan:
    """Read the project, store its sources as a version, and write down where its spans are now."""
    texts, marks = scan_project(project)
    if project.root not in texts:
        raise BuildError(f"root file {project.root!r} not found under {project.source}")
    spans, issues = store.read_spans(project), store.issues(project)
    owner, orphans, guessed = matching.assign(marks, texts, spans)
    quotes, found = follow_quotes(project, texts, store.quotes(spans), issues)
    store.save_spans(project, marks, texts, owner, orphans, quotes)
    version = snapshot(project, texts)
    return Scan(version, texts, marks, owner, [row for row, _ in orphans], guessed, quotes, found, issues)


def build(project: Project) -> BuildData:
    """Scan, snapshot, typeset and show the result; returns the page data. The project is held
    only to read it at the start and to switch the page at the end, not while the copy is typeset and rendered."""
    with store.building(project):
        with store.locked(project):
            project = load_project(project.dir)  # its rules may have changed while another build ran
            scan = scan_for_build(project)
        made = format_of(project).typeset(project, scan.texts, scan.marks, scan.found, trusted(project))
        data = page_data(project, scan, made)
        with store.locked(project):
            show(project, data, made.beside_pdf)
    return data


def show(project: Project, data: BuildData, beside_pdf: dict[str, Path]) -> None:
    """Switch the page to a new build: its data is replaced in one step. The rendering shown before stays until the
    PDF changes again, for open pages that still ask for its images; older ones go."""
    old = read_data(project)
    for suffix, path in beside_pdf.items():  # copied for an unchanged PDF too: the lines they name can have moved
        shutil.copy(path, rendered_pdf(project, data["pdf_sha"]).with_suffix(suffix))
    write_json(project.cache / "data.json", data)
    if old and old["pdf_sha"] != data["pdf_sha"]:
        keep = {rendered(project, d["pdf_sha"]) for d in (old, data)}
        for folder in set((project.cache / "renders").iterdir()) - keep:
            shutil.rmtree(folder, ignore_errors=True)


def page_data(project: Project, scan: Scan, made: Typeset) -> BuildData:
    """Render the typeset document, and tell where its issues and marks stand on the pages."""
    rendering = render_pages(project, made.pdf)
    placed = {str(n): placement(project, scan, made, issue) for n, issue in scan.issues.items()}
    place_badges(placed.values(), rendering["page_w"], rendering["page_h"])
    old, sha = read_data(project), rendering["pdf_sha"]
    if old and old["pdf_sha"] == sha:
        photos = old["photos"]
    else:
        photos = photographs(rendered_pdf(project, sha), made.figures, rendering)
    working = any(issue["turn"] == "agent" for issue in scan.issues.values())
    return {
        "layout": LAYOUT,
        **rendering,
        "built_at": store.now(),
        "version": scan.version,
        "source_sha": source_sha(scan.texts),
        "issues": placed,
        "unassigned": [loose_mark(scan, made, m) for m in scan.marks if m.index not in scan.owner],
        "orphans": scan.gone,
        "guessed": [guess(scan, m) for m in scan.marks if m.index in scan.guessed],
        "unplaced": sorted({n for span in made.unplaced if (n := scan.issue_of(span)) is not None}),
        "elsewhere": edits_elsewhere(project, scan, placed, old["version"]) if old and working else [],
        "photos": photos,
    }


def placement(project: Project, scan: Scan, made: Typeset, issue: Thread) -> Placement:
    """Where an issue stands and how its text reads: from its marks and quotes, else from its box."""
    n, texts = issue["n"], scan.texts
    own, mine, lost = scan.marks_of(n), scan.quotes_of(n), scan.lost(n)
    if not (own or mine or lost):
        return box_place(issue)
    lines = [(m.file, m.line, m.end_line) for m in own]
    for rel, start, end in (scan.found[i] for i in mine if i in scan.found):
        lines.append((rel, line_of(texts[rel], start), line_of(texts[rel], end)))
    file, line = "", 0
    if own:
        file, line = own[0].file, own[0].line
    elif mine:
        first = scan.quotes[mine[0]]
        file, line = first["file"], first.get("line", 0)
    before, after = issue_text(texts, own, project) if own else (issue["before"], "")
    rects = [rect for m in own for rect in span_rects(made, f"m{m.index}", m.role)]
    rects += [rect for i in mine for rect in span_rects(made, f"q{i}", "box" if issue["box"] else "quote")]
    rects = rects or box_rects(issue["box"])
    return {
        "file": file,
        "line": line,
        "lines": lines,
        "rects": rects,
        "badges": [],
        "page": first_page(rects),
        "before": before,
        "after": "\n".join(filter(None, [after, *(scan.quotes[i]["text"] for i in mine)])),
        "rev": store.LOST if lost else store.text_rev(scan.reads(n)),
        "lost": lost,
    }


def loose_mark(scan: Scan, made: Typeset, mark: Mark) -> LooseMark:
    """A mark that no issue owns."""
    rects = span_rects(made, f"m{mark.index}", mark.role)
    return {
        "key": mark.key,
        "file": mark.file,
        "line": mark.line,
        "macro": mark.macro,
        "label": mark.label,
        "role": mark.role,
        "text": mark.text(scan.texts[mark.file])[:EXCERPT],
        "rects": rects,
        "page": first_page(rects),
    }


def guess(scan: Scan, mark: Mark) -> Guess:
    """A mark given to its issue by its place alone."""
    return {"issue": scan.owner[mark.index], "key": mark.key, "text": mark.text(scan.texts[mark.file])[:EXCERPT]}


def span_rects(made: Typeset, span: str, kind: RectKind) -> list[MarkRect]:
    return [{**rect, "k": kind} for rect in made.rects.get(span, ())]


def read_data(project: Project) -> BuildData | None:
    """What the last build found out; None as well if that was written in another layout: then a build is due."""
    data = read_json(project.cache / "data.json", None)
    return data if data and data.get("layout") == LAYOUT else None


def edits_elsewhere(project: Project, scan: Scan, placed: dict[str, Placement], since: int) -> list[Passage]:
    """The passages that were edited after a version and that no issue and no loose mark stands on."""
    before = next((v["files"] for v in versions(project) if v["version"] == since), None)
    if before is None:
        return []
    taken = [lines for place in placed.values() for lines in place["lines"]]
    taken += [(m.file, m.line, m.line) for m in scan.marks if m.index not in scan.owner]
    out: list[Passage] = []
    for rel, new in scan.texts.items():
        name = before.get(rel, "")
        if name == sha1(new):
            continue
        lines = new.splitlines()
        for lo, hi in passages.Edit(kept_text(project, name) or "", new).changed():
            text = "\n".join(lines[lo - 1 : hi]).strip()
            if text and not any(file == rel and first <= hi and lo <= last for file, first, last in taken):
                out.append({"file": rel, "line": lo, "text": text[:EXCERPT]})
    return out


def is_stale(project: Project, data: BuildData) -> bool:
    return source_sha(format_of(project).read(project)) != data["source_sha"]


def read_box(project: Project, pdf: Path, data: BuildData, box: DrawnBox) -> tuple[str, str, int]:
    """What is printed inside a box the author drew on the pages of a PDF, and the source file and line at its first
    line."""
    x = (box["x"] + min(box["w"], 0.05)) * data["page_w"]
    y = (box["y"] + min(box["h"] / 2, 0.01)) * data["page_h"]
    where = format_of(project).locate(project, pdf, box["page"], x, y)
    return box_text(pdf, data, box), *where
