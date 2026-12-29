"""One build of a document: read it, store a version, have its format typeset it, and tell where every issue stands."""

from __future__ import annotations

import re
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from . import formats, matching, store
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
    blobs = project.dir / "snapshots" / "blobs"
    files = {rel: sha1(text) for rel, text in texts.items()}
    for rel, name in files.items():
        if not (blobs / name).exists():
            write_file(blobs / name, texts[rel].encode("utf-8"))
    index.append({"version": len(index) + 1, "ts": store.now(), "sha": sha, "files": files})
    write_json(project.dir / "snapshots" / "index.json", index)
    return index[-1]["version"]


def version_text(project: Project, version: int, rel: str) -> str | None:
    entry = next((v for v in versions(project) if v["version"] == version), None)
    if entry is None or rel not in entry["files"]:
        return None
    return (project.dir / "snapshots" / "blobs" / entry["files"][rel]).read_text(encoding="utf-8")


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


def find_quote(texts: dict[str, str], row: Span) -> Place | None:
    """Where a quote row stands in the sources: the occurrence nearest its remembered line, however its lines are
    broken now. A quote that has no text of its own is a point, which stays at its line if the text there is gone."""
    rel, line = row["file"], row.get("line", 0)
    if rel not in texts:
        return None
    text = texts[rel]
    found = [m.span() for m in _with_any_breaks(row["text"] or row.get("at", "")).finditer(text)]
    if found:
        start, end = min(found, key=lambda span: abs(line_of(text, span[0]) - line)) if line else found[0]
        return rel, start, end if row["text"] else start
    if row["text"] or not line:
        return None
    starts = [0, *(m.end() for m in re.finditer("\n", text))]
    start = starts[min(line, len(starts)) - 1]  # the last line if the file is shorter now
    return rel, start, start


def _with_any_breaks(quote: str) -> re.Pattern[str]:
    """A pattern for the words of a quote with any space between them, but a blank line only where it has one."""
    parts = re.split(r"(\s+)", quote.strip())
    one_break = r"(?:[^\S\n]+(?:\n[^\S\n]*)?|\n[^\S\n]*)"  # each space can match in one way only: a long quote is quick
    gaps = [r"\s+" if gap.count("\n") > 1 else one_break for gap in parts[1::2]]
    words = [re.escape(word) for word in parts[::2]]
    return re.compile("".join(word + gap for word, gap in zip(words, [*gaps, ""], strict=True)) or r"(?!)")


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
    found: dict[int, Place]  # position in `quotes` -> its place in the texts
    issues: dict[int, Thread]

    def marks_of(self, n: int) -> list[Mark]:
        return [m for m in self.marks if self.owner.get(m.index) == n]

    def quotes_of(self, n: int) -> list[int]:
        """The positions of an issue's quotes."""
        return [i for i, row in enumerate(self.quotes) if row["issue"] == n]

    def lost(self, n: int) -> bool:
        """Whether some of the text of an issue is gone."""
        return any(i not in self.found for i in self.quotes_of(n)) or any(row["issue"] == n for row in self.orphans)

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
    version = snapshot(project, texts)
    spans = store.read_spans(project)
    owner, orphans, guessed = matching.assign(marks, texts, spans)
    quotes = store.quotes(spans)
    found = {i: place for i, row in enumerate(quotes) if (place := find_quote(texts, row))}
    for i, (rel, start, _) in found.items():
        quotes[i]["file"], quotes[i]["line"] = rel, line_of(texts[rel], start)
    store.save_spans(project, marks, texts, owner, orphans, quotes)
    return Scan(
        version, texts, marks, owner, [row for row, _ in orphans], guessed, quotes, found, store.issues(project)
    )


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
    gone = [row for i, row in enumerate(scan.quotes) if i not in scan.found]
    return {
        "layout": LAYOUT,
        **rendering,
        "built_at": store.now(),
        "version": scan.version,
        "source_sha": source_sha(scan.texts),
        "issues": placed,
        "unassigned": [loose_mark(scan, made, m) for m in scan.marks if m.index not in scan.owner],
        "orphans": scan.orphans + gone,
        "guessed": [guess(scan, m) for m in scan.marks if m.index in scan.guessed],
        "unplaced": sorted({n for span in made.unplaced if (n := scan.issue_of(span)) is not None}),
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


def is_stale(project: Project, data: BuildData) -> bool:
    return source_sha(format_of(project).read(project)) != data["source_sha"]


def read_box(project: Project, pdf: Path, data: BuildData, box: DrawnBox) -> tuple[str, str, int]:
    """What is printed inside a box the author drew on the pages of a PDF, and the source file and line at its first
    line."""
    x = (box["x"] + min(box["w"], 0.05)) * data["page_w"]
    y = (box["y"] + min(box["h"] / 2, 0.01)) * data["page_h"]
    where = format_of(project).locate(project, pdf, box["page"], x, y)
    return box_text(pdf, data, box), *where
