"""Typeset a copy of a LaTeX document that records where every span lands.

The document itself is only read. The copy lives in the project's cache: files the document inputs are written there
with position probes around each mark and quote. Everything in it is a file of its own, never a link: what is typeset
can run programs that write (makeindex, LuaTeX), and TeX keeps those below the folder they run in, but not from
following a link out of it.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from ...errors import BuildError
from ...marks import Mark, line_of
from ...project import Project
from ...shapes import Rect, SpanRect
from ...system import is_link, patiently
from ...util import encoded_for, path_in, printed, run_tool, tool_env
from ..base import Place, Typeset
from .scan import literal, pieces, whole_parts

ENGINES = {"pdflatex": "-pdf", "xelatex": "-xelatex", "lualatex": "-lualatex"}
OUT = "_tr_out"
MAX_RETRIES = 8  # each of them runs latexmk
AHEAD = 300  # letters to look through for the text that follows a quote
ERROR_AT = re.compile(r"^(\S.*?\.(?:tex|ltx)):(\d+):", re.M | re.I)
# An error in the log, also one in a package, with the lines in which the package goes on: "(fontspec)  The font ..."
ERROR = re.compile(r"^(?:! |\S.*?\.\w+:\d+:).*(?:\n\([\w-]+\) .*)*", re.M)
RC_FILES = (".latexmkrc", "latexmkrc")
GENERATED = {".aux", ".log", ".out", ".toc", ".lof", ".lot", ".blg", ".fls", ".fdb_latexmk", ".gz", ".synctex"}
GENERATED |= {".xdv", ".nav", ".snm", ".bcf", ".idx", ".ind", ".ilg", ".glo", ".gls", ".trpos"}
PROGRAMS = {".exe", ".com", ".bat", ".cmd"}  # Windows would take one in the copy for the program of that name
# \trpos{key}{a|b} writes a P record where it stands and, through \vadjust, a B record at the left edge of the
# box its line is set in. It does nothing while its argument is being copied (contents, running heads).
# \includegraphics (but for beamer's <overlay> form) writes an I record: its page, reference point and size.
PROBES = r"""\makeatletter
\ifdefined\pdfsavepos\else\ifdefined\savepos
  \let\pdfsavepos\savepos \def\pdflastxpos{\lastxpos}\def\pdflastypos{\lastypos}\fi\fi
\newwrite\trpos@out \immediate\openout\trpos@out=\jobname.trpos
\newcount\trpos@page
\ifdefined\AddToHook
  \AddToHook{shipout/before}{\global\advance\trpos@page\@ne}\def\trpos@pageno{\the\trpos@page}
\else \def\trpos@pageno{\the\c@page}\fi
\protected\def\trpos@rec#1{\pdfsavepos
  \begingroup\edef\x{\endgroup\write\trpos@out{#1 \noexpand\trpos@pageno\space
    \noexpand\the\pdflastxpos\space\noexpand\the\pdflastypos\space\the\hsize\space\the\baselineskip
    \space\the\@totalleftmargin\space\the\linewidth}}\x}
\protected\def\trpos@do#1#2{\ifmmode\else\leavevmode\fi\trpos@rec{P #1 #2}\vadjust{\trpos@rec{B #1 #2}}}
\def\trpos#1#2{\ifx\protect\@typeset@protect\trpos@do{#1}{#2}\fi}
\AtBeginDocument{\immediate\write\trpos@out{G \the\paperwidth\space\the\paperheight\space
  \the\textwidth\space\the\textheight\space\the\columnwidth\space\the\columnsep\space
  \the\oddsidemargin\space\the\topmargin\space\the\headheight\space\the\headsep\space
  \the\hoffset\space\the\voffset}}
\newbox\trpos@box
\def\trpos@opt#1{\@ifnextchar[{\trpos@optb{#1}}{\trpos@put{#1}}}
\def\trpos@optb#1[#2]{\@ifnextchar[{\trpos@optc{#1[#2]}}{\trpos@put{#1[{#2}]}}}
\def\trpos@optc#1[#2]{\trpos@put{#1[#2]}}
\def\trpos@put#1#2{\leavevmode\setbox\trpos@box\hbox{\trpos@graphic#1{#2}}\pdfsavepos
  \edef\x{\write\trpos@out{I \noexpand\trpos@pageno\space\noexpand\the\pdflastxpos\space\noexpand\the\pdflastypos
    \space\the\wd\trpos@box\space\the\ht\trpos@box\space\the\dp\trpos@box}}\x\box\trpos@box\endgroup}
\AtBeginDocument{\ifdefined\includegraphics
  \let\trpos@graphic\includegraphics
  \protected\def\includegraphics{\@ifnextchar<\trpos@graphic
    {\begingroup\@ifstar{\trpos@opt*}{\trpos@opt{}}}}\fi}
\makeatother
"""


def probed(texts: dict[str, str], marks: list[Mark], quotes: dict[int, Place]) -> dict[str, Place]:
    """Where probes go: around every mark (m<index>), and around every piece of a quote (q<row>.<piece>) that TeX
    typesets as running text. A quote without any gets two probes in front of the text that follows."""
    unread = {rel: literal(texts[rel]) for rel in {rel for rel, _, _ in quotes.values()}}
    whole = {rel: whole_parts(texts[rel], parts) for rel, parts in unread.items()}
    spans = {f"m{m.index}": (m.file, m.start, m.end) for m in marks}
    for i, (rel, start, end) in quotes.items():
        parts = pieces(texts[rel], start, end, whole[rel])
        if not parts:
            ahead = pieces(texts[rel], end, min(end + AHEAD, len(texts[rel])), whole[rel])
            parts = [(ahead[0][0],) * 2 if ahead else (start, start)]
        for k, (lo, hi) in enumerate(parts):
            if not any(a < at < b for a, b in unread[rel] for at in (lo, hi)):
                spans[f"q{i}.{k}"] = (rel, lo, hi)
    return spans


def instrument(texts: dict[str, str], spans: dict[str, Place], root: str) -> dict[str, str]:
    """Each file's text with a probe before and after every span."""
    cuts: dict[str, list[tuple[int, int, str]]] = {rel: [] for rel in texts}
    for key, (rel, start, end) in spans.items():
        cuts[rel] += [(start, 1, f"\\trpos{{{key}}}{{a}}"), (end, 0, f"\\trpos{{{key}}}{{b}}")]
    out = {}
    for rel, text in texts.items():
        parts, last = [], 0
        for offset, _, probe in sorted(cuts[rel]):
            parts += [text[last:offset], probe]
            last = offset
        out[rel] = "".join([*parts, text[last:]])
    out[root] = "\\input{trpos.tex}" + out[root]
    return out


def files_beside(project: Project, texts: dict[str, str]) -> dict[str, Path]:
    """Every file of the document's folder that the copy needs besides its texts, by its path there. Hidden entries,
    the review project, programs and what TeX left behind are not part of it; a link counts as what it leads to."""
    home, root = project.source.resolve(), Path(project.root)
    printed_by = tuple(f"{Path(rel).with_suffix('').as_posix()}." for rel in texts)
    skip_bbl = "\\bibliography{" in texts[project.root] or "\\addbibresource" in texts[project.root]
    found: dict[str, Path] = {}

    def left_behind(rel: Path) -> bool:
        if rel.suffix.lower() in PROGRAMS:
            return True
        ours = rel.suffix in GENERATED or (rel.suffix == ".bbl" and skip_bbl)
        return rel == root.with_suffix(".pdf") or (ours and rel.as_posix().startswith(printed_by))

    def visit(folder: Path, at: Path, above: tuple[Path, ...]) -> None:
        for entry in folder.iterdir():
            rel = at / entry.name
            if entry.name.startswith(".") or entry.name == OUT:
                continue
            if entry.is_dir():
                real = entry.resolve()
                if real != project.dir and real not in above and not home.is_relative_to(real):
                    with contextlib.suppress(PermissionError):
                        visit(entry, rel, (*above, real))
            elif entry.is_file() and rel.as_posix() not in texts and not left_behind(rel):
                found[rel.as_posix()] = entry

    visit(project.source, Path(), ())
    return found


def remove(folder: Path) -> None:
    patiently(lambda: shutil.rmtree(folder))


def clear(work: Path, files: set[str]) -> None:
    """Take out of the copy what the document does not have, and every link. TeX's own output stays."""
    folders = {parent.as_posix() for rel in files for parent in Path(rel).parents} | {OUT}

    def surplus(path: Path, expected: set[str]) -> bool:
        rel = path.relative_to(work)
        return is_link(path) or (rel.parts[0] != OUT and rel.as_posix() not in expected)

    for at, subfolders, others in os.walk(work):
        for path in (Path(at, name) for name in others):
            if surplus(path, files):
                path.unlink()
        for name in list(subfolders):
            path = Path(at, name)
            if surplus(path, folders):
                subfolders.remove(name)
                path.unlink() if is_link(path) else remove(path)


def copy_if_changed(path: Path, copy: Path) -> None:
    """A copy keeps the time of its file, which tells the next build that it is up to date."""
    was = path.stat()
    if copy.exists() and (copy.stat().st_size, copy.stat().st_mtime_ns) == (was.st_size, was.st_mtime_ns):
        return
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, copy)
    os.utime(copy, ns=(was.st_atime_ns, was.st_mtime_ns))


def mirror(project: Project, files: dict[str, str]) -> None:
    """Bring the copy up to date: `files` are written, the others copied if they changed."""
    work, beside = project.work, files_beside(project, files)
    clear(work, {*files, *beside, "trpos.tex"})
    for rel, path in beside.items():
        with contextlib.suppress(FileNotFoundError, PermissionError):  # deleted this moment, or not ours to read
            copy_if_changed(path, work / rel)
    contents = {rel: encoded_for(project.source / rel, text) for rel, text in files.items()}
    for rel, content in {**contents, "trpos.tex": PROBES.encode()}.items():
        for folder in (work, work / OUT):  # \include writes an .aux to the same place in the output
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        if not (work / rel).exists() or (work / rel).read_bytes() != content:
            (work / rel).write_bytes(content)


def rc_files(project: Project) -> list[Path]:
    """The document's own latexmk configuration: a program that latexmk would run."""
    return [path for name in RC_FILES if (path := project.source / name).is_file()]


def latexmk_configuration(project: Project, trusted: bool) -> list[str]:
    """The options that make latexmk read the user's configuration, and the document's only if the user trusts it.
    Without -norc it would also run a file of that name that the document wrote into the copy."""
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or "~/.config").expanduser()
    own = [config_home / "latexmk" / "latexmkrc", Path("~/.latexmkrc").expanduser()]
    files = next(([path] for path in own if path.is_file()), [])
    files += rc_files(project)[:1] if trusted else []
    return ["-norc", *(part for path in files for part in ("-r", path.as_posix()))]


def run_latexmk(project: Project, trusted: bool) -> str | None:
    """Run latexmk in the copy; return the error lines of the log if it fails, naming files as in the document."""
    work, env = project.work, tool_env()
    for var in ("TEXINPUTS", "BIBINPUTS", "BSTINPUTS"):
        env[var] = f"{work.as_posix()}//{os.pathsep}"
    env["max_print_line"] = "10000"  # keep each error on one line of the log, whatever the path length
    cmd = ["latexmk", *latexmk_configuration(project, trusted), ENGINES[project.engine], "-synctex=1"]
    cmd += ["-interaction=nonstopmode", "-file-line-error"]
    cmd += ["-halt-on-error", "-silent", f"-outdir={OUT}", project.root]
    try:
        run = run_tool(cmd, cwd=work, env=env)
    except BuildError:  # stopped half way
        remove(work / OUT)
        raise
    if run.returncode == 0:
        return None
    log = work / OUT / f"{project.stem}.log"
    errors = ERROR.findall(log.read_text(encoding="utf-8", errors="replace")) if log.exists() else []
    said = "\n".join(errors[:12]) or (run.stdout + run.stderr).decode("utf-8", "replace")[-1500:]
    for folder in (work, work.resolve()):
        said = re.sub(re.escape(f"{folder.as_posix()}/"), "", said, flags=re.I)  # TeX Live writes c: for C:
    return said


def hints(project: Project, texts: dict[str, str], trusted: bool) -> str:
    """What the copy of a document lacks, for a build that failed: it can be the reason."""
    said = ""
    if any("{../" in text for text in texts.values()):
        said += "\nFiles above the document's folder (../) are not in the copy that is typeset."
        said += " Take the folder that holds them all as the document's folder."
    if (files := rc_files(project)) and not trusted:
        said += f"\nThe document's own {files[0].name} was not used, since it can run any program."
        said += f" If the author trusts it: stet trust {project.dir}"
    return said


def typeset_with_probes(project: Project, texts: dict[str, str], spans: dict[str, Place], trusted: bool) -> set[str]:
    """Typeset the copy. A probe can stand where TeX cannot take it, such as in front of an \\item: after a failure the
    spans on the failing line go without, and all of a quote if it fails again; then all quotes, then all marks. Returns
    the spans that have probes."""
    spans, tries, failed = dict(spans), 0, set()
    while True:
        mirror(project, instrument(texts, spans, project.root))
        error = run_latexmk(project, trusted)
        if error is None:
            return set(spans)
        remove(project.work / OUT)  # a failed run can leave an .aux that fails every later run
        if not spans:
            raise BuildError("latexmk failed:\n" + error + hints(project, texts, trusted))
        bad = spans_at(error, project, texts, spans) if tries < MAX_RETRIES else []
        bad = bad or [key for key in spans if key.startswith("q")] or list(spans)
        struck = {_whole(key) for key in bad}
        again = struck & failed
        spans = {key: span for key, span in spans.items() if key not in bad and _whole(key) not in again}
        failed |= struck
        tries += 1


def spans_at(error: str, project: Project, texts: dict[str, str], spans: dict[str, Place]) -> list[str]:
    """The spans that cover the line at which TeX stopped, or else the quotes that have pieces on both sides of it."""
    at = ERROR_AT.search(error)
    if at is None:
        return []
    work = project.work.resolve()
    file, line = path_in(work, work / at[1]), int(at[2])
    lines = {
        key: (line_of(texts[rel], start), line_of(texts[rel], end))
        for key, (rel, start, end) in spans.items()
        if rel == file
    }
    covering = [key for key, (first, last) in lines.items() if first <= line <= last]
    before = {_whole(key) for key, (first, _) in lines.items() if first < line}
    after = {_whole(key) for key, (_, last) in lines.items() if last > line}
    return covering or [key for key in lines if _whole(key) in before & after]


@dataclass
class Geometry:
    """The lengths of a page's layout in TeX's points, in the order of a G record."""

    pw: float
    ph: float
    tw: float
    th: float
    cw: float
    sep: float
    odd: float
    top: float
    headh: float
    heads: float
    hoff: float
    voff: float

    def fractions(self, page: int, x: float, top: float, w: float, h: float) -> Rect:
        """A rectangle, given from the page's bottom left, as fractions of the page from its top left."""
        return {"p": page, "x": x / self.pw, "y": (self.ph - top) / self.ph, "w": w / self.pw, "h": h / self.ph}


@dataclass
class Point:
    """Where a probe was printed, in TeX's points from the page's bottom left."""

    page: int
    x: float
    y: float
    hsize: float
    baselineskip: float
    indent: float  # of the lines in the list around it
    linewidth: float
    box: float | None  # the left edge of the box its line is set in, if that was recorded


def read_positions(path: Path) -> tuple[Geometry, dict[str, tuple[Point, Point]], list[Rect]]:
    """The page layout, the two points of each probed span, and the rectangles of the included graphics."""
    records = [line.split() for line in path.read_text(encoding="utf-8", errors="replace").splitlines()]
    layout = next((f for f in records if f[:1] == ["G"]), None)
    if layout is None:
        raise BuildError("the document was typeset, but told no positions")
    geo = Geometry(*(float(length[:-2]) for length in layout[1:]))
    boxes = {(f[1], f[2]): int(f[4]) / 65536 for f in records if f[:1] == ["B"]}
    points: dict[tuple[str, str], Point] = {}
    figures: list[Rect] = []
    for f in records:
        if f[:1] == ["I"]:
            wd, ht, dp = (float(length[:-2]) for length in f[4:7])
            figures.append(geo.fractions(int(f[1]), int(f[2]) / 65536, int(f[3]) / 65536 + ht, wd, ht + dp))
        elif f[:1] == ["P"]:
            lengths = (float(length[:-2]) for length in f[6:10])
            points[f[1], f[2]] = Point(
                int(f[3]), int(f[4]) / 65536, int(f[5]) / 65536, *lengths, boxes.get((f[1], f[2]))
            )
    spans = {
        key: (point, points[key, "b"]) for (key, end), point in points.items() if end == "a" and (key, "b") in points
    }
    return geo, spans, figures


def _column(p: Point, geo: Geometry) -> tuple[float, float]:
    """The left and right edge of the box that a point's line is set in."""
    if p.box is not None:
        return p.box, p.box + p.hsize
    # it was not recorded (the point sits inside a nested box): place it by the page layout
    left = 72.27 + geo.hoff + geo.odd
    if p.hsize > 0.75 * geo.tw:
        return left, left + geo.tw
    if p.x < left + geo.cw + geo.sep / 2:
        return left, left + geo.cw
    return left + geo.cw + geo.sep, left + geo.tw


def _line(p: Point, column: tuple[float, float]) -> tuple[float, float]:
    """Where the lines around a point begin and end in its column: in a list they are indented."""
    return column[0] + p.indent, min(column[1], column[0] + p.indent + p.linewidth)


def rects_for(a: Point, b: Point, geo: Geometry) -> list[SpanRect]:
    """The rectangles between the two points of a span."""
    col_top = geo.ph - (72.27 + geo.voff + geo.top + geo.headh + geo.heads)
    col_bot = col_top - geo.th
    bs = a.baselineskip or 12.0
    up, down = 0.76 * bs, 0.28 * bs
    out: list[SpanRect] = []

    def add(page: int, x0: float, x1: float, y_hi: float, y_lo: float, reg: tuple[float, float]) -> None:
        if y_hi > y_lo:
            box = geo.fractions(page, x0, y_hi, max(x1, x0 + 3) - x0, y_hi - y_lo)
            out.append({**box, "lo": reg[0] / geo.pw, "hi": reg[1] / geo.pw})

    ra, rb = _column(a, geo), _column(b, geo)
    la, lb = _line(a, ra), _line(b, rb)
    same_flow = a.page == b.page and ra == rb and b.y <= a.y + 0.5 * bs
    if same_flow and abs(a.y - b.y) < 0.5 * bs:
        add(a.page, a.x, b.x, a.y + up, a.y - down, ra)
        return out
    add(a.page, a.x, la[1], a.y + up, a.y - down, ra)
    if same_flow:
        add(a.page, min(la[0], lb[0]), max(la[1], lb[1]), a.y - down, b.y + up, ra)
    else:
        add(a.page, *la, a.y - down, col_bot, ra)
        add(b.page, *lb, col_top, b.y + up, rb)
    add(b.page, lb[0], b.x, b.y + up, b.y - down, rb)
    return out


def typeset(
    project: Project, texts: dict[str, str], marks: list[Mark], quotes: dict[int, Place], trusted: bool
) -> Typeset:
    spans = probed(texts, marks, quotes)
    placed = {_whole(key) for key in typeset_with_probes(project, texts, spans, trusted)}
    out = project.work / OUT / project.stem
    geo, points, figures = read_positions(out.with_name(f"{out.name}.trpos"))
    synctex = out.with_name(f"{out.name}.synctex.gz")
    rects: dict[str, list[SpanRect]] = {}
    for key in spans:
        if key in points:
            rects.setdefault(_whole(key), []).extend(rects_for(*points[key], geo))
    return Typeset(
        pdf=out.with_name(f"{out.name}.pdf"),
        rects=rects,
        figures=figures,
        unplaced=[key for key in [f"m{m.index}" for m in marks] + [f"q{i}" for i in quotes] if key not in placed],
        beside_pdf={".synctex.gz": synctex} if synctex.exists() else {},
    )


def _whole(key: str) -> str:
    """The span that a probed piece belongs to."""
    return key.partition(".")[0]


def locate(project: Project, pdf: Path, page: int, x: float, y: float) -> tuple[str, int]:
    """Source file and line typeset at a point of a page (in points from its top left), from SyncTeX; ('', 0) if it
    cannot tell."""
    cmd = ["synctex", "edit", "-o", f"{page}:{x:.1f}:{y:.1f}:{pdf.name}"]
    said = printed(run_tool(cmd, cwd=pdf.parent))
    name, line = re.search(r"^Input:(.+)$", said, re.M), re.search(r"^Line:(\d+)$", said, re.M)
    if not (name and line):
        return "", 0
    rel = path_in(project.work, project.work / name.group(1).strip())
    return (rel, int(line.group(1))) if rel else ("", 0)
