"""A typeset document as the images of its pages, and what is printed in a part of one. Uses poppler."""

from __future__ import annotations

import os
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .errors import BuildError
from .project import Project
from .shapes import DrawnBox, Rect, Rendering
from .system import patiently
from .util import printed, run_tool, sha1, write_file

DPI = 150
SHARPER = (300, 450)  # resolutions a page is rendered in when the author zooms in
LARGEST = 150e6  # pixels of the largest image worth rendering: a poster of size A0 in 300 dpi, not in 450
WHITE_SHARE = 0.3  # a graphic with less white than this counts as a photograph


def rendered(project: Project, pdf_sha: str) -> Path:
    """The folder of one rendered PDF: its page images, the PDF (review.pdf) and its SyncTeX file."""
    return project.cache / "renders" / pdf_sha


def rendered_pdf(project: Project, pdf_sha: str) -> Path:
    return rendered(project, pdf_sha) / "review.pdf"


def render_pages(project: Project, built: Path) -> Rendering:
    """Render a PDF as one PNG per page, unless that is done already; returns their names, the PDF's hash and the size
    of its pages in points. The folder appears in one step and is complete."""
    info = printed(run_tool(["pdfinfo", built.name], cwd=built.parent, check=True))
    count = re.search(r"^Pages:\s+(\d+)", info, re.M)
    size = re.search(r"^Page size:\s+([\d.]+) x ([\d.]+)", info, re.M)
    if not count or not size:
        raise BuildError("the document was typeset, but its PDF has no pages")
    sha = sha1(built.read_bytes())
    folder = rendered(project, sha)
    if not folder.is_dir():
        new = folder.with_suffix(".new")
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        shutil.copy(built, new / "review.pdf")

        def render(page: int) -> None:
            cmd = ["pdftoppm", "-r", str(DPI), "-png", "-f", str(page), "-l", str(page)]
            run_tool([*cmd, "review.pdf", "p"], cwd=new, check=True)

        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            list(pool.map(render, range(1, int(count[1]) + 1)))
        patiently(lambda: new.rename(folder))
    names = sorted(p.name for p in folder.glob("p-*.png"))
    return {"pdf_sha": sha, "pages": names, "page_w": float(size[1]), "page_h": float(size[2])}


def sharper(data: Rendering) -> list[int]:
    """The resolutions the pages of a build can be had in besides DPI."""
    area = data["page_w"] * data["page_h"] / 72**2
    return [dpi for dpi in SHARPER if area * dpi**2 <= LARGEST]


def sharper_page(page: Path, dpi: int) -> Path:
    """The image of a rendered page in a sharper resolution, rendered unless that is done already. It is kept beside
    the page and appears in one step."""
    path = page.with_name(f"sharp-{dpi}-{page.name}")
    if path.is_file():
        return path
    number = page.stem.removeprefix("p-")
    cmd = ["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", number, "-l", number, "review.pdf"]
    write_file(path, run_tool(cmd, cwd=page.parent, check=True).stdout)
    return path


def crop(data: Rendering, page: int, box: Rect | DrawnBox, dpi: int) -> list[str]:
    """Poppler's options for one box (fractions of the page) of one page."""
    w, h = data["page_w"] * dpi / 72, data["page_h"] * dpi / 72
    options = {"-f": page, "-l": page, "-r": dpi, "-x": max(0, int(box["x"] * w)), "-y": max(0, int(box["y"] * h))}
    options |= {"-W": max(1, int(box["w"] * w)), "-H": max(1, int(box["h"] * h))}
    return [str(part) for option in options.items() for part in option]


def photographs(pdf: Path, figures: list[Rect], data: Rendering) -> list[Rect]:
    """The graphics that are not drawn on a white ground, as plots and diagrams are."""

    def is_photo(figure: Rect) -> bool:
        cmd = ["pdftoppm", "-gray", *crop(data, figure["p"], figure, 24), pdf.name]
        raw = run_tool(cmd, cwd=pdf.parent, check=True).stdout
        pixels = raw.split(b"\n", 3)[-1]  # a PGM: magic, size, depth, then one byte per pixel
        return sum(value >= 240 for value in pixels) < WHITE_SHARE * len(pixels)

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        return [figure for figure, photo in zip(figures, pool.map(is_photo, figures), strict=True) if photo]


def box_text(pdf: Path, data: Rendering, box: DrawnBox) -> str:
    """The text printed inside the box."""
    cmd = ["pdftotext", *crop(data, box["page"], box, 72), pdf.name, "-"]
    return " ".join(printed(run_tool(cmd, cwd=pdf.parent)).split())[:1200]
