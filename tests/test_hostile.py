"""What a document from somebody else may do while it is typeset: write in its copy, and nowhere else."""

import shutil

import pytest

from conftest import built, edit, needs_tex
from stet import config, service
from stet.errors import BuildError, Refused
from stet.project import Project

NOTES = "What the author wrote.\n"


def say(project: Project, tex: str) -> None:
    edit(project, "\\maketitle", f"\\maketitle {tex}")


@needs_tex
@pytest.mark.parametrize("target", ["notes.txt", "data/notes.txt", "out/notes.txt"])
def test_a_program_that_tex_may_run_does_not_reach_the_authors_files(paper, tmp_path, target):
    outside = tmp_path / "outside"
    for folder in (paper.source, paper.source / "data", outside):
        folder.mkdir(exist_ok=True)
        (folder / "notes.txt").write_text(NOTES, encoding="utf-8")
    (paper.source / "out").symlink_to(outside)  # a link that came with the document
    (paper.source / "x.idx").write_text("\\indexentry{word}{1}\n", encoding="utf-8")
    say(paper, f"\\immediate\\write18{{makeindex -o {target} x.idx}}")
    service.build(paper)
    assert "theindex" in (paper.work / target).read_text(encoding="utf-8")  # it did run
    assert (
        (paper.source / target).read_text(encoding="utf-8")
        == (outside / "notes.txt").read_text(encoding="utf-8")
        == NOTES
    )
    say(paper, "again")
    service.build(paper)
    assert (paper.source / target).read_text(encoding="utf-8") == NOTES


@needs_tex
def test_a_lua_document_does_not_reach_the_authors_files(paper):
    paper.engine = "lualatex"
    paper.save()
    (paper.source / "notes.txt").write_text(NOTES, encoding="utf-8")
    say(paper, '\\directlua{local f = io.open("notes.txt", "w") f:write("gone") f:close()}')
    service.build(paper)
    assert (paper.work / "notes.txt").read_text(encoding="utf-8") == "gone" and (paper.source / "notes.txt").read_text(
        encoding="utf-8"
    ) == NOTES


@needs_tex
def test_links_planted_in_the_copy_are_not_followed(paper, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "main.log").write_text(NOTES, encoding="utf-8")
    (paper.work / "sections").parent.mkdir(parents=True)
    (paper.work / "sections").symlink_to(outside)
    (paper.work / "_tr_out").symlink_to(outside)
    service.build(paper)
    assert [path.name for path in outside.iterdir()] == ["main.log"] and (outside / "main.log").read_text(
        encoding="utf-8"
    ) == NOTES


@pytest.mark.parametrize("name", ["cache", "snapshots", "events.jsonl", "cache/build", "cache/renders"])
def test_a_project_with_a_link_in_it_is_refused(paper, tmp_path, name):
    path = paper.dir / name
    path.parent.mkdir(exist_ok=True)
    path.symlink_to(tmp_path)
    with pytest.raises(Refused, match="is a link"):
        config.load_project(paper.dir)


@pytest.mark.parametrize("root", ["-pdflatex=./evil.tex", "../main.tex", "/main.tex", "a`touch ran`.tex", 'a"b.tex'])
def test_a_main_file_that_latexmk_would_take_for_more_is_refused(paper, root):
    with pytest.raises(Refused, match="cannot be the main file"):
        config.create_project(str(paper.source), root, "", "", [])
    paper.root = root
    paper.save()
    with pytest.raises(Refused, match="cannot be the main file"):
        config.load_project(paper.dir)


# ---- the copy ----


@needs_tex
def test_the_copy_follows_the_document(paper):
    figures = paper.source / "figures"
    figures.mkdir()
    (figures / "data.csv").write_text("1\n", encoding="utf-8")
    (figures / "loop").symlink_to(figures)
    (paper.source / "all").symlink_to(paper.source.parent)
    (paper.source / ".venv").mkdir()
    (paper.source / ".venv" / "large.bin").touch()
    (paper.source / "main.aux").write_text("\\old", encoding="utf-8")
    (paper.source / "values.out").write_text("2\n", encoding="utf-8")
    (figures / "pdflatex.EXE").touch()
    (paper.source / "kpsewhich.bat").touch()
    service.build(paper)

    def copied() -> set[str]:
        files = (path.relative_to(paper.work) for path in paper.work.rglob("*") if path.is_file())
        return {path.as_posix() for path in files if path.parts[0] != "_tr_out"}

    texts = {"main.tex", "sections/method.tex", "trpos.tex"}
    assert copied() == texts | {"figures/data.csv", "values.out"}
    before = (paper.work / "figures" / "data.csv").stat()
    (paper.source / "values.out").unlink()
    service.build(paper)
    assert copied() == texts | {"figures/data.csv"}
    assert (paper.work / "figures" / "data.csv").stat().st_ctime_ns == before.st_ctime_ns  # not copied again
    (figures / "data.csv").write_text("3\n", encoding="utf-8")
    service.build(paper)
    assert (paper.work / "figures" / "data.csv").read_text(encoding="utf-8") == "3\n"
    shutil.rmtree(figures)
    say(paper, "\\input{figures/data.csv}")
    with pytest.raises(BuildError, match="not found"):
        service.build(paper)


@needs_tex
def test_a_document_in_another_encoding_is_typeset_as_it_is(paper):
    root = paper.source / "main.tex"
    text = root.read_text(encoding="utf-8").replace(
        "\\begin{document}", "\\usepackage[latin1]{inputenc}\n\\begin{document}"
    )
    root.write_bytes(text.replace("\\maketitle", "\\maketitle caf\xe9 \\revised{\xfcber}").encode("latin-1"))
    keys = [mark for mark in service.build(paper)["unassigned"] if mark["text"] == "über"]
    assert len(keys) == 1 and b"caf\xe9" in (paper.work / "main.tex").read_bytes() and built(paper)["pages"]
