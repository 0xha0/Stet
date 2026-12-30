"""A second format, as small as one can be: it shows that nothing outside of `stet.formats.tex` knows LaTeX."""

import re

import pytest

from conftest import built, drawn_box, needs_poppler
from stet import build, config, formats, service, store
from stet.formats import Format, Typeset
from stet.marks import Mark, line_of
from stet.shapes import DrawnBox

LINE = 20  # points from one line to the next
W, H = 400, 300


def pdf(lines: list[str]) -> bytes:
    """One page that prints each line in Courier."""
    text = "".join(f"({line}) Tj 0 -{LINE} Td " for line in lines)
    stream = f"BT /F 10 Tf 40 {H - 40} Td {text}ET"
    objects = [
        "<</Type/Catalog/Pages 2 0 R>>",
        "<</Type/Pages/Kids[3 0 R]/Count 1>>",
        f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {W} {H}]/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>>>",
        f"<</Length {len(stream)}>>stream\n{stream}\nendstream",
        "<</Type/Font/Subtype/Type1/BaseFont/Courier>>",
    ]
    out, at = "%PDF-1.4\n", []
    for i, body in enumerate(objects, 1):
        at.append(len(out))
        out += f"{i} 0 obj{body}endobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in at)
    trailer = f"trailer<</Size {len(at) + 1}/Root 1 0 R>>\nstartxref\n{len(out)}\n%%EOF"
    return f"{out}xref\n0 {len(at) + 1}\n0000000000 65535 f \n{table}{trailer}".encode()


class Plain(Format):
    """Lines of text; `+new+` is an addition where a rule names `+`."""

    suffixes, engines = (".txt",), ("none",)

    def mark_name(self, written):
        return written

    def survey(self, project):
        return {"files": list(self.read(project))}

    def read(self, project):
        return {project.root: (project.source / project.root).read_text(encoding="utf-8")}

    def marks(self, text, rules, file=""):
        found = []
        for rule in rules:
            sign = re.escape(rule.macro)
            for m in re.finditer(rf"{sign}([^\n]+?){sign}", text):
                line = line_of(text, m.start())
                segs = [(rule.args[0], *m.span(1))]
                found.append(Mark(file, rule.macro, rule.label, *m.span(), line, line, segs))
        return found

    def typeset(self, project, texts, marks, quotes, trusted):
        project.work.mkdir(parents=True, exist_ok=True)
        path, text = project.work / "out.pdf", texts[project.root]
        path.write_bytes(pdf(text.splitlines()))

        def place(start, end):
            y, column = 30 + LINE * (line_of(text, start) - 1), start - text.rfind("\n", 0, start) - 1
            box = {"x": (40 + 6 * column) / W, "y": y / H, "w": 6 * (end - start) / W, "h": 12 / H}
            return [{"p": 1, **box, "lo": 40 / W, "hi": 360 / W}]

        rects = {f"m{m.index}": place(m.start, m.end) for m in marks}
        rects |= {f"q{key}": place(start, end) for key, (_, start, end) in quotes.items()}
        return Typeset(path, rects)

    def locate(self, project, pdf, page, x, y):
        return project.root, round((y - 36) / LINE) + 1

    def source_span(self, text, line, printed):
        start = text.find(printed)
        return ((start, start + len(printed)), printed) if start >= 0 else None


@pytest.fixture
def plain(tmp_path, monkeypatch):
    monkeypatch.setattr(formats, "FORMATS", [*formats.FORMATS, Plain()])
    source = tmp_path / "notes"
    source.mkdir()
    (source / "notes.txt").write_text(
        "The first line.\nHere is +a new word+ to read.\nThe last line.\n", encoding="utf-8"
    )
    return config.resolve_project(
        config.create_project(str(source), "notes.txt", "Notes", "", [{"macro": "+", "args": ["added"]}])
    )


@needs_poppler
def test_a_document_of_another_format_goes_through_a_whole_review(plain):
    (mark,) = service.build(plain)["unassigned"]
    n = service.open_issue(plain, "agent", "A word", "It was missing.", marks=[mark["key"]])
    quoted = service.open_issue(plain, "agent", "End", "Is it?", kind="comment", file="notes.txt", quote="last")
    service.build(plain)
    issues = {issue["n"]: issue for issue in service.view(plain)["issues"]}
    assert (issues[n]["line"], issues[n]["before"], issues[n]["after"]) == (
        2,
        "Here is to read.",
        "Here is a new word to read.",
    )
    box: DrawnBox = {"page": 1, "x": 0.1, "y": 32 / H, "w": 0.8, "h": 10 / H}
    noted = service.note(plain, box)
    drawn = store.issues(plain)[noted]
    assert (drawn["title"], drawn_box(plain, noted)["line"]) == ("The first line.", 1)
    service.resolve_marks(plain, n, "added")
    assert "Here is a new word to read." in (plain.source / "notes.txt").read_text(encoding="utf-8")
    service.build(plain)
    assert service.view(plain).get("viewer") == "pages" and not issues[quoted]["lost"]
    assert build.is_stale(plain, built(plain)) is False
