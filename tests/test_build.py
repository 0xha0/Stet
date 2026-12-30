import asyncio
import csv
import json
import re
import signal
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager

import pytest

from conftest import PAPER_RULES, built, drawn_box, edit, free_port, needs_tex
from stet import build as builder
from stet import cli, config, service, store, util
from stet.errors import BuildError, Refused
from stet.formats.tex import typeset
from stet.formats.tex.scan import read
from stet.pdf import box_text, rendered, rendered_pdf
from stet.shapes import DrawnBox, Quoted, Span

pytestmark = needs_tex


def build_marks(project):
    return builder.scan_project(project)[1]


def inside_page(rects):
    return all(min(r["x"], r["y"]) >= 0 and r["x"] + r["w"] <= 1 and r["y"] + r["h"] <= 1 for r in rects)


def shown(project, n):
    return next(i for i in service.view(project)["issues"] if i["n"] == n)


def loose(project, **want):
    return next(u for u in built(project)["unassigned"] if want.items() <= u.items())


@pytest.fixture
def claim(paper):
    """The paper built, with one issue on its removed-and-added pair of marks; returns the issue number."""
    keys = [u["key"] for u in service.build(paper)["unassigned"]]
    n = service.open_issue(
        paper, "agent", "soften the claim", "the reviewer found it too strong", source="R1-C2", marks=keys[1:3]
    )
    service.build(paper)
    return n


def test_two_column_paper_places_every_mark(paper):
    out = service.build(paper)
    data = built(paper)
    assert (out["version"], out["pages"], len(out["unassigned"])) == (1, 1, 7)
    assert all(u["rects"] and inside_page(u["rects"]) for u in data["unassigned"])
    by_key = {u["key"]: u for u in data["unassigned"]}
    long_mark = by_key["sections/method.tex:2:4"]["rects"]
    assert len(long_mark) == 3 and all(r["hi"] < 0.52 for r in long_mark)  # stays in the left column
    assert long_mark[1]["x"] == pytest.approx(long_mark[1]["lo"]) and long_mark[1]["x"] + long_mark[1][
        "w"
    ] == pytest.approx(long_mark[1]["hi"])
    assert sorted(p.name for p in rendered(paper, data["pdf_sha"]).glob("p-*.png")) == data["pages"]
    assert not (paper.source / "trpos.tex").exists() and not list(paper.source.glob("*.aux"))


def test_single_column_xelatex_document_places_every_mark(thesis):
    service.build(thesis)
    data = built(thesis)
    assert [u["role"] for u in data["unassigned"]] == ["removed", "added", "note", "added"]
    assert all(u["rects"] and inside_page(u["rects"]) for u in data["unassigned"])
    assert all("lo" in r and r["lo"] < 0.3 < 0.7 < r["hi"] for u in data["unassigned"] for r in u["rects"])
    assert data["page_w"] == pytest.approx(595.3, abs=0.5)  # A4


def test_two_sided_book_with_front_matter_and_boxes(book):
    service.build(book)
    data = built(book)
    title, odd, even, boxed = (u["rects"] for u in data["unassigned"])
    assert len(data["pages"]) == 4
    # sheets, not printed page numbers: contents on sheet 1, chapter on 3; the title's copies are not recorded
    assert [{r["p"] for r in rects} for rects in (title, odd, even, boxed)] == [{3}, {3}, {4}, {4}]
    assert len(title) == 1 and len(odd) == len(even) == 3
    # the full middle line follows the mirrored margins of each page
    assert odd[1]["w"] == pytest.approx(even[1]["w"], abs=0.002) and abs(odd[1]["x"] - even[1]["x"]) > 0.01
    assert all(
        r["lo"] > even[1]["lo"] + 0.3 and r["hi"] <= even[1]["hi"] + 0.002 for r in boxed
    )  # inside the right box


def test_a_round_between_author_and_agent(paper, claim):
    issue = shown(paper, claim)
    assert issue["turn"] == "user" and len(issue["rects"]) == 2 and issue["page"] == 1
    assert "The old claim was too strong." in issue["before"] and "The old claim" not in issue["after"]
    assert "stated with its condition" in issue["after"] and "\\revised" not in issue["after"]

    service.post(paper, claim, "user", "say what the condition is", "fix")
    (waiting,) = service.inbox(paper)
    assert (waiting["n"], waiting["decision"], waiting["file"], waiting["line"]) == (claim, "fix", "main.tex", 16)

    edit(paper, "The new\nclaim is stated with its condition.", "It holds for one observed link.")
    assert service.meta(paper)["stale"] is True
    out = service.build(paper)
    assert out["version"] == 2 and len(out["unassigned"]) == 5 and out["orphans"] == []
    assert [g["issue"] for g in out["guessed"]] == [claim]  # the rewritten mark was followed by its place
    service.post(paper, claim, "agent", "now names the condition")
    issue = shown(paper, claim)
    assert (issue["turn"], issue["rounds"], issue["entries"][-1]["version"]) == ("user", 2, 2)
    assert "It holds for one observed link." in service.diff_versions(paper, 1, 2, "main.tex")
    assert service.diff_versions(paper, 1, 2, "sections/method.tex") == ""


def test_a_proposal_goes_to_the_author_and_their_choice_to_the_agent(paper, claim):
    service.post(paper, claim, "user", "too long", "fix")
    assert "note" in service.reply(paper, claim, "I would cut the second half")
    ask = {"question": "Cut it?", "options": [{"label": "Cut", "recommended": True}, {"label": "Keep", "closes": True}]}
    assert "note" not in service.reply(paper, claim, "I would cut the second half", ask)
    assert shown(paper, claim)["ask"]["question"] == "Cut it?" and service.inbox(paper) == []
    service.post(paper, claim, "user", "and fix the comma", "pick", pick="Cut")
    (waiting,) = service.inbox(paper)
    assert (waiting["decision"], waiting["round"][-1]["pick"]["label"]) == ("pick", "Cut")
    assert waiting["round"][-1]["text"] == "and fix the comma"
    edit(paper, "stated with its condition", "stated")
    service.build(paper)
    assert "note" not in service.reply(paper, claim, "cut")
    service.reply(paper, claim, "cut; or restore it?", ask)
    service.post(paper, claim, "user", "thanks", "pick", pick="Keep")
    assert "note" not in service.reply(paper, claim, "kept") and shown(paper, claim)["turn"] == "closed"
    count = len(service.view(paper)["issues"])
    with pytest.raises(Refused):
        service.open_issue(paper, "agent", "t", "why", ask={"question": "q", "options": []})
    assert len(service.view(paper)["issues"]) == count  # a refused question leaves no empty issue behind


def test_a_confirmed_issue_reopens_only_when_its_own_text_changes(paper, claim):
    service.post(paper, claim, "user", "", "ok")
    edit(paper, "More filler text follows", "Much more filler text follows")  # other words on the same source line
    service.build(paper)
    assert (shown(paper, claim)["turn"], service.counts(paper)["closed"]) == ("closed", 1)
    edit(paper, "stated with its condition", "stated with a condition")
    service.build(paper)
    assert (shown(paper, claim)["turn"], shown(paper, claim)["changed"]) == ("user", True)


def test_resolving_marks_edits_the_source_and_keeps_the_issue_closed(paper, claim):
    service.post(paper, claim, "user", "", "ok")
    assert service.resolve_marks(paper, claim, "added") == {"issue": claim, "files": ["main.tex"], "marks_resolved": 2}
    text = (paper.source / "main.tex").read_text(encoding="utf-8")
    assert "The old claim was too strong." not in text and "\\revised{The new" not in text and "The new\nclaim" in text
    out = service.build(paper)
    assert len(out["unassigned"]) == 5 and out["orphans"] == []
    issue = shown(paper, claim)
    assert (issue["turn"], issue["changed"], issue["lost"]) == ("closed", False, False)
    assert {r["k"] for r in issue["rects"]} == {"quote"} and len(
        issue["rects"]
    ) >= 2  # the removed text's place and the kept text
    assert "The old claim was too strong." in issue["before"] and issue["entries"][-1]["event"] == "kept-added"
    edit(paper, "claim is stated with its condition", "claim is restated")
    service.build(paper)
    issue = shown(paper, claim)
    assert (issue["turn"], issue["lost"]) == ("user", False) and "claim is restated" in issue["after"]


@pytest.mark.parametrize("encoding", ["utf-8", "latin-1"])
def test_resolving_marks_leaves_every_other_byte(paper, encoding):
    root = paper.source / "main.tex"
    text = root.read_text(encoding="utf-8").replace("\\maketitle", "\\maketitle caf\xe9")
    root.write_bytes(text.replace("\n", "\r\n", 15).encode(encoding))  # and the line ends are mixed
    root.chmod(0o640)
    mode = root.stat().st_mode
    marks = [m for m in build_marks(paper) if m.file == "main.tex"]
    n = service.open_issue(paper, "agent", "t", "x", marks=[marks[0].key, marks[-1].key])
    before = root.read_bytes()
    service.resolve_marks(paper, n, "added")
    old, new = (content.split(b"\r\n") for content in (before, root.read_bytes()))
    changed = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    assert len(changed) == 2 and all(b"\\" in a for a, _ in changed)
    assert "caf\xe9".encode(encoding) in root.read_bytes() and root.stat().st_mode == mode


def test_marks_are_resolved_in_a_file_with_old_line_ends(paper):
    root = paper.source / "main.tex"
    root.write_bytes(root.read_bytes().replace(b"\\maketitle", b"\\maketitle % a remark").replace(b"\n", b"\r"))
    (mark, *_) = build_marks(paper)
    service.resolve_marks(paper, service.open_issue(paper, "agent", "t", "x", marks=[mark.key]), "added")
    assert b"\n" not in root.read_bytes() and mark.key not in [m.key for m in build_marks(paper)]


def test_a_confirmed_deletion_stays_closed_after_it_is_resolved(paper):
    keys = [u["key"] for u in service.build(paper)["unassigned"]]
    n = service.open_issue(paper, "agent", "drop the remark", "not needed", marks=[keys[5]])
    service.build(paper)
    service.post(paper, n, "user", "", "ok")
    service.resolve_marks(paper, n, "added")
    assert "an unneeded remark" not in (paper.source / "sections/method.tex").read_text(encoding="utf-8")
    service.build(paper)
    issue = shown(paper, n)
    assert (issue["turn"], issue["lost"], issue["file"], bool(issue["rects"])) == (
        "closed",
        False,
        "sections/method.tex",
        True,
    )


def test_rejecting_marks_puts_the_old_text_back(paper, claim):
    service.resolve_marks(paper, claim, "removed")
    text = " ".join((paper.source / "main.tex").read_text(encoding="utf-8").split())
    assert "The old claim was too strong. More filler" in text and "stated with its condition" not in text


def test_issues_on_quoted_source_text(paper):
    service.build(paper)
    quote = "The paper ends here with a sentence the agent may comment on."
    n = service.open_issue(
        paper, "agent", "be specific", "no number here", kind="comment", file="main.tex", quote=quote
    )
    m = service.open_issue(
        paper, "agent", "direct edit", "why", file="main.tex", quote="ordinary words", before="plain words"
    )
    service.build(paper)
    issue = shown(paper, n)
    assert issue["rects"] and issue["rects"][0]["k"] == "quote" and (issue["line"], issue["after"]) == (23, quote)
    assert shown(paper, m)["before"] == "plain words"
    before = len(store.read_events(paper))
    for file, quote, marks in (
        ("main.tex", "filler", None),
        ("none.tex", "x", None),
        ("", "", ["main.tex:1:99"]),
    ):
        with pytest.raises(Refused):
            service.open_issue(paper, "agent", "t", "x", file=file, quote=quote, marks=marks)
    assert len(store.read_events(paper)) == before  # a refused issue leaves nothing behind


def test_a_quote_tex_cannot_carry_is_left_unplaced(paper):
    service.build(paper)
    edit(paper, "The paper ends here", "The paper \\label{sec:end}ends here")
    n = service.open_issue(paper, "agent", "t", "x", kind="comment", file="main.tex", quote="sec:end")
    m = service.open_issue(
        paper, "agent", "t", "x", kind="comment", file="main.tex", quote="The first paragraph has no change"
    )
    edit(paper, "\\section{Conclusion}", "\\section{Conclusion}\\cite{somekey}")
    k = service.open_issue(paper, "agent", "t", "x", kind="comment", file="main.tex", quote="somekey")
    out = service.build(paper)
    assert out["unplaced"] == [k] and shown(paper, m)["rects"] and not shown(paper, k)["rects"]
    assert shown(paper, n)["lost"] is False and service.build(paper)["unplaced"] == [k]  # and the next build works too


def test_marks_and_quotes_that_tex_cannot_carry_do_not_stop_a_build(paper):
    edit(paper, "{\\textcolor{blue}{#1}}", "{{\\color{blue}#1}}")  # this one may stand around an item
    edit(
        paper,
        "\\section{Conclusion}",
        """\\begin{itemize} \\revised{\\item One point.} \\end{itemize}
\\begin{verbatim}
A listing with \\revised{a macro} in it.
\\end{verbatim}
\\section{Conclusion}""",
    )
    out = service.build(paper)
    assert [mark["text"] for mark in out["unassigned"]].count("\\item One point.") == 1
    assert not any("a macro" in mark["text"] for mark in out["unassigned"])
    n = service.open_issue(paper, "agent", "t", "x", marks=[loose(paper, text="\\item One point.")["key"]])
    m = service.open_issue(paper, "agent", "t", "x", kind="comment", file="main.tex", quote="A listing with")
    assert service.build(paper)["unplaced"] == [n, m]
    assert (shown(paper, n)["page"], shown(paper, n)["line"], shown(paper, n)["lost"]) == (0, 22, False)
    assert all(mark["rects"] for mark in built(paper)["unassigned"])  # the others keep their places
    box: DrawnBox = {"page": 1, "x": 0, "y": 0, "w": 1, "h": 1}
    assert "trpos" not in box_text(rendered_pdf(paper, built(paper)["pdf_sha"]), built(paper), box)


def test_a_confirmed_issue_stays_closed_while_its_words_stay(paper, claim):
    """Its lines are broken elsewhere, its marks resolved, and the words beside what was deleted are edited."""
    quote = "More filler text follows the change so the line breaks differ."
    n = service.open_issue(paper, "agent", "t", "x", file="main.tex", quote=quote)
    keys = [mark["key"] for mark in service.reconcile(paper)["unassigned"] if mark["file"] == "main.tex"]
    both = service.open_issue(paper, "agent", "t", "x", marks=[keys[0], keys[-1]])
    service.build(paper)
    for issue in (claim, n, both):
        service.post(paper, issue, "user", "", "ok")
    edit(paper, "filler text follows the change so", "filler text\n  follows the change so")
    service.build(paper)
    assert shown(paper, n)["turn"] == "closed" and shown(paper, n)["rects"]
    service.resolve_marks(paper, claim, "added")
    edit(paper, "The new\nclaim is stated", "The new claim\nis stated")
    service.build(paper)
    edit(paper, "on the page.", "on a page.")
    service.build(paper)
    assert shown(paper, claim)["turn"] == "closed"
    edit(
        paper,
        "\\revised{This sentence was added in the current round.}",
        "This sentence was added in the current round.",
    )
    service.link(paper, both, [])
    rows = store.read_spans(paper)
    first: Span = {
        "issue": both,
        "file": "main.tex",
        "macro": None,
        "text": "This sentence was added in the current round.",
    }
    store.write_spans(paper, [*rows, first])  # the first of its two marks is a quote now
    service.build(paper)
    assert shown(paper, both)["turn"] == "closed"


def test_a_box_drawn_on_the_page_opens_a_comment(paper):
    service.build(paper)
    r = loose(paper, key="main.tex:16:1")["rects"][0]
    n = service.note(
        paper, {"page": 1, "x": r["x"] - 0.01, "y": r["y"] - 0.004, "w": r["w"] + 0.02, "h": r["h"] + 0.008}
    )
    box = drawn_box(paper, n)
    assert "old claim" in box["text"] and (box["file"], box["line"]) == ("main.tex", 16)
    issue = shown(paper, n)
    assert (issue["rects"][0]["k"], issue["turn"], issue["page"], len(issue["badges"])) == ("box", "user", 1, 1)
    service.build(paper)
    assert shown(paper, n)["rects"][0]["k"] == "box"
    service.withdraw(paper, n)
    assert n not in store.issues(paper) and not store.quotes(store.read_spans(paper))


def test_a_drawn_box_moves_with_its_text(paper):
    service.build(paper)
    r = loose(paper, key="main.tex:16:1")["rects"][0]
    n = service.note(paper, {"page": r["p"], "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]})
    assert store.issues(paper)[n]["title"] == "The old claim was too strong."
    edit(paper, "\\section{Introduction}", "\\section{Introduction}\nA new paragraph.\n\nAnd another one.\n")
    service.build(paper)
    moved = shown(paper, n)
    assert "old claim" in moved["after"] and not moved["lost"]
    assert moved["rects"][0]["k"] == "box" and moved["rects"][0]["y"] > r["y"] + 0.01
    edit(paper, "The old claim", "A quite different")
    assert service.build(paper)["orphans"] == []
    reworded = shown(paper, n)
    assert "A quite different was" in reworded["after"] and reworded["rects"][0]["y"] == moved["rects"][0]["y"]


def draw(paper, *rects):
    """Draw one box around all of the rectangles."""
    x, y = min(r["x"] for r in rects), min(r["y"] for r in rects)
    w, h = max(r["x"] + r["w"] for r in rects) - x, max(r["y"] + r["h"] for r in rects) - y
    return service.note(paper, {"page": rects[0]["p"], "x": x - 0.005, "y": y, "w": w + 0.01, "h": h})


def rects_of(paper, *quotes):
    """Where some quotes of the source are printed, one list for each."""
    issues = [
        service.open_issue(paper, "agent", "t", "x", kind="comment", file="main.tex", quote=quote) for quote in quotes
    ]
    service.build(paper)
    return [shown(paper, n)["rects"] for n in issues]


TABLE = """\\begin{tabular}{l p{3cm}}
\\hline
Alpha case & what the first row says, in words that need more than one line \\\\
Beta case & the second row \\\\
\\hline
\\end{tabular}"""
LISTED = """\\begin{itemize}
\\item The first point of the list.
\\item The second point of the list.
\\end{itemize}

A closing paragraph below the list."""


@pytest.mark.parametrize(
    ("text", "ends", "count"),
    [(TABLE, ("Alpha case", "the second row"), 4), (LISTED, ("The first point", "A closing paragraph"), 3)],
)
def test_a_box_over_a_table_or_a_list_holds_all_of_it(paper, text, ends, count):
    edit(paper, "The paper ends here", f"{text}\n\nThe paper ends here")
    first, last = rects_of(paper, *ends)
    n = draw(paper, *first, *last)
    below = "Words above that push everything down. " * 20
    edit(paper, "\\section{Conclusion}", f"\\section{{Conclusion}}\n{below}\n")
    service.build(paper)
    issue = shown(paper, n)
    moved = [shown(paper, k)["rects"][0] for k in (n - 2, n - 1)]
    assert len(issue["rects"]) >= count and not issue["lost"]
    assert issue["rects"][0]["y"] == pytest.approx(moved[0]["y"]) and moved[0]["y"] > first[0]["y"]
    column = (moved[0]["lo"], moved[0]["hi"])
    assert all(column[0] - 0.01 <= r["x"] and r["x"] + r["w"] <= column[1] + 0.01 for r in issue["rects"])
    assert all(r["h"] < 0.05 for r in issue["rects"])  # each cell and item for itself


def test_the_lines_of_a_list_item_start_at_its_indent(paper):
    item = "A point that goes on for so long that it does not fit on one line of any column in this paper."
    edit(paper, "The paper ends here", f"\\begin{{itemize}}\n\\item {item}\n\\end{{itemize}}\n\nThe paper ends here")
    (lines,) = rects_of(paper, item)
    assert len(lines) > 1 and all(line["x"] == pytest.approx(lines[0]["x"], abs=1e-3) for line in lines)
    assert lines[0]["x"] > lines[0]["lo"] + 0.01


def test_a_quote_of_a_running_head_leaves_the_pages_as_they_are(paper):
    edit(paper, "\\maketitle", "\\markboth{A journal}%\n{The authors}\n\n\\maketitle")
    service.build(paper)
    before = [issue["rects"] for issue in built(paper)["issues"].values()], len(built(paper)["pages"])
    for quote in ("\\markboth{A journal}%", "\\markboth{A journal}%\n{The authors}", "{The authors}"):
        n = service.open_issue(paper, "agent", "Head", "Is it right?", kind="comment", file="main.tex", quote=quote)
        service.build(paper)
        places = {k: issue["rects"] for k, issue in built(paper)["issues"].items() if int(k) < n}
        assert (list(places.values())[: len(before[0])], len(built(paper)["pages"])) == before


def test_a_deleted_text_leaves_its_issue_where_it_was(paper):
    quote = "More filler text follows the change so the line breaks differ."
    ((r, *_),) = rects_of(paper, quote)
    n = draw(paper, r)
    edit(paper, "More filler text follows the change so the line breaks differ.", "")
    edit(paper, "\\section{Introduction}", "\\section{Introduction}\nA new paragraph.\n\nAnother one.\n")
    assert n in [row["issue"] for row in service.build(paper)["orphans"]]
    issue = shown(paper, n)
    assert issue["lost"] and issue["rects"][0]["y"] > r["y"] + 0.01  # not the place it was drawn at
    service.link(paper, n, [])
    assert n not in [row["issue"] for row in service.build(paper)["orphans"]]
    assert not shown(paper, n)["lost"] and shown(paper, n)["rects"] == issue["rects"]


def test_an_issue_goes_to_all_the_places_that_were_edited_for_it(paper):
    ((r, *_),) = rects_of(paper, "The first paragraph has no change at all")
    n = draw(paper, r)
    service.post(paper, n, "user", "say this in the conclusion as well", "fix")
    edit(paper, "The paper ends here", "Nothing changed at all. The paper ends here")
    out = service.build(paper)
    assert [(row["file"], "Nothing changed" in row["text"]) for row in out["elsewhere"]] == [("main.tex", True)]
    assert "requote" in service.reply(paper, n, "done")["note"]
    places: list[Quoted] = [
        {"file": "main.tex", "quote": "The first paragraph has no change at all"},
        {"file": "main.tex", "quote": "Nothing changed at all."},
    ]
    service.requote(paper, n, places)
    service.build(paper)
    issue = shown(paper, n)
    assert len({r["y"] for r in issue["rects"]}) >= 2 and {r["k"] for r in issue["rects"]} == {"box"}
    assert len(issue["lines"]) == 2
    unclear: list[Quoted] = [{"file": "main.tex", "quote": "filler"}]
    for wrong in ([], unclear):
        with pytest.raises(Refused):
            service.requote(paper, n, wrong)


def test_an_edit_in_place_needs_nothing_more_from_the_agent(paper):
    ((r, *_),) = rects_of(paper, "The paper ends here with a sentence")
    n = draw(paper, r)
    service.post(paper, n, "user", "say more", "fix")
    edit(paper, "the agent may comment on.", "the agent may comment on. It says more now.")
    out = service.build(paper)
    assert out["elsewhere"] == [] and out["orphans"] == []
    assert "note" not in service.reply(paper, n, "done")


def test_unchanged_sources_do_not_make_a_new_version(paper):
    assert [service.build(paper)["version"], service.build(paper)["version"]] == [1, 1]
    assert (
        json.loads((paper.dir / "snapshots" / "index.json").read_text(encoding="utf-8"))[0]["files"].keys()
        == read(paper).keys()
    )
    view = service.view(paper)
    assert (view["built_at"], view["events"]) == (service.meta(paper)["built_at"], service.meta(paper)["events"])


def test_the_command_line_and_the_mcp_server_offer_the_same_operations(paper, capsys):
    from stet.server import mcp
    from stet.tools import TOOLS

    assert sorted(t.name for t in asyncio.run(mcp.list_tools())) == sorted(t.__name__ for t in TOOLS)
    slug = config.register(paper)
    assert cli.main(["build", slug]) == 0
    keys = [u["key"] for u in json.loads(capsys.readouterr().out)["unassigned"]]
    assert cli.main(["open-issue", slug, "a title", "why", "--marks", json.dumps(keys[:1]), "--source", "R1"]) == 0
    assert json.loads(capsys.readouterr().out) == {"issue": 1}
    assert cli.main(["reply", slug, "1", "done"]) == 0 and cli.main(["status", slug]) == 0
    assert json.loads(capsys.readouterr().out.split("}\n", 1)[1])["user"] == 1
    assert cli.main(["reply", slug, "7", "x"]) == 1 and "no issue #7" in capsys.readouterr().err


def png(path, grey):
    """Write a 60 x 40 PNG of one shade."""

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head, rows = struct.pack(">IIBBBBB", 60, 40, 8, 0, 0, 0, 0), (b"\0" + bytes([grey]) * 60) * 40
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    )


def test_photographs_are_told_from_plots(paper):
    png(paper.source / "photo.png", 90)
    png(paper.source / "plot.png", 255)
    edit(paper, "\\usepackage{xcolor}", "\\usepackage{xcolor}\\usepackage{graphicx}")
    figures = "\\includegraphics[width=60bp]{plot}\n\\includegraphics[width=60bp,height=40bp]{photo}\n\n"
    figures += "\\includegraphics*[0,0][30,20]{photo}\n\n\\includegraphics{plot.png}\n\n"
    edit(paper, "The paper ends here", figures + "The paper ends here")
    service.build(paper)
    data = built(paper)
    sizes = [(round(p["w"] * data["page_w"]), round(p["h"] * data["page_h"])) for p in data["photos"]]
    assert sizes == [(60, 40), (30, 20)] and inside_page(data["photos"])


def test_a_retracted_reply_becomes_the_draft_again(paper, claim):
    service.post(paper, claim, "user", "still too strong", "fix")
    assert shown(paper, claim)["draft"] == ""
    store.save_draft(paper, claim, "one more thing")
    service.retract(paper, claim)
    assert (shown(paper, claim)["turn"], shown(paper, claim)["draft"]) == ("user", "still too strong\n\none more thing")


def test_the_diff_of_an_issue_holds_only_its_own_lines(paper, claim):
    edit(paper, "The new\nclaim is stated", "The new\nclaim is now stated")
    edit(paper, "The paper ends here", "The paper stops here")
    service.build(paper)
    own, whole = service.diff_versions(paper, 1, 2, issue=claim), service.diff_versions(paper, 1, 2)
    assert "now stated" in own and "stops here" not in own
    assert "now stated" in whole and "stops here" in whole


def test_an_issue_with_replies_is_not_dropped(paper, claim):
    with pytest.raises(Refused, match="already has replies"):
        service.withdraw(paper, claim)
    n = service.note(paper, {"page": 1, "x": 0.9, "y": 0.9, "w": 0.05, "h": 0.05})
    service.withdraw(paper, n)
    assert [issue["n"] for issue in service.view(paper)["issues"]] == [claim]


def test_linking_marks_drops_what_the_issue_lost(paper, claim):
    main = paper.source / "main.tex"
    (added,) = [row["text"] for row in store.read_spans(paper) if row["issue"] == claim and row["macro"] == "revised"]
    main.write_text(re.sub(r"\\revised\{The new\s+claim[^}]*\}", "", main.read_text(encoding="utf-8")))
    assert [row["text"] for row in service.build(paper)["orphans"]] == [added]
    assert shown(paper, claim)["lost"]
    service.link(paper, claim, [])
    assert service.build(paper)["orphans"] == [] and not shown(paper, claim)["lost"]


def test_the_agent_reads_the_latest_round_only(paper, claim):
    service.post(paper, claim, "user", "shorter", "fix")
    service.reply(paper, claim, "done")
    service.post(paper, claim, "user", "shorter still", "fix")
    (issue,) = service.inbox(paper)
    assert [entry["text"] for entry in issue["round"]] == ["done", "shorter still"] and issue["earlier_rounds"] == 1


def test_an_existing_project_is_registered_by_command(paper, capsys):
    assert cli.main(["register", str(paper.dir)]) == 0
    assert json.loads(capsys.readouterr().out) == {"project": paper.slug} and config.registry()
    assert cli.main(["register", str(paper.source)]) == 1
    assert "no review project" in capsys.readouterr().err


# ---- what others do while a build runs ----


def soon(fn, *args, **kwargs):
    """The result of a call made in another thread, as a request to the service is; fails if it has to wait."""
    pool = ThreadPoolExecutor(1)
    try:
        return pool.submit(fn, *args, **kwargs).result(timeout=5)
    finally:
        pool.shutdown(wait=False)


@contextmanager
def paused_build(project, monkeypatch, module, step):
    """A build in another thread that stands still before the given step until the block ends; yields its future."""
    run, reached, go = getattr(module, step), threading.Event(), threading.Event()

    def pause(*args):
        reached.set()
        assert go.wait(60)
        return run(*args)

    with monkeypatch.context() as patch, ThreadPoolExecutor(1) as pool:
        patch.setattr(module, step, pause)
        building = pool.submit(service.build, project)
        try:
            assert reached.wait(60)
            yield building
        finally:
            go.set()
            wait([building])


def test_everything_can_be_written_while_a_build_runs(paper, claim, monkeypatch):
    end = "The paper ends here with a sentence the agent may comment on."
    r = loose(paper, key="sections/method.tex:2:4")["rects"][0]
    free = [u["key"] for u in built(paper)["unassigned"]]
    edit(paper, "More filler text follows", "Much more filler text follows")
    with paused_build(paper, monkeypatch, typeset, "run_latexmk") as building:
        soon(service.post, paper, claim, "user", "shorter", "fix")
        soon(service.retract, paper, claim)
        soon(service.post, paper, claim, "user", "much shorter", "fix")
        soon(store.save_draft, paper, claim, "and one more thing")
        noted = soon(service.note, paper, {"page": 1, "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]})
        quoted = soon(service.open_issue, paper, "agent", "t", "why", kind="comment", file="main.tex", quote=end)
        linked = soon(service.open_issue, paper, "agent", "t", "why")
        soon(service.link, paper, linked, free[:1])
        dropped = soon(service.note, paper, {"page": 1, "x": 0.1, "y": 0.1, "w": 0.1, "h": 0.02})
        soon(service.withdraw, paper, dropped)
        soon(service.set_rules, paper, [*PAPER_RULES, {"macro": "zhu", "args": ["note"]}])
        assert not building.done()
    assert building.result()["version"] == 2
    issue = shown(paper, claim)
    assert (issue["turn"], issue["draft"], issue["entries"][-1]["text"]) == (
        "agent",
        "and one more thing",
        "much shorter",
    )
    assert shown(paper, noted)["rects"][0]["k"] == "box" and shown(paper, quoted)["turn"] == "user"
    assert dropped not in store.issues(paper)
    service.build(paper)  # which places what was opened meanwhile
    assert all(shown(paper, n)["rects"] and shown(paper, n)["rev"] for n in (claim, noted, quoted, linked))
    assert free[0] not in [u["key"] for u in built(paper)["unassigned"]]


def test_everything_can_be_written_while_the_text_of_a_box_is_read(paper, claim, monkeypatch):
    read_box = builder.read_box

    def read_slowly(*args):
        assert soon(store.open_issue, paper, "agent", "change", "meanwhile") == claim + 1
        return read_box(*args)

    monkeypatch.setattr(builder, "read_box", read_slowly)
    assert service.note(paper, {"page": 1, "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.05}) == claim + 2


def test_a_verdict_given_during_a_build_is_on_the_text_the_author_saw(paper, claim, monkeypatch):
    seen = shown(paper, claim)["rev"]
    other = service.open_issue(paper, "agent", "t", "why", marks=[loose(paper, macro="accepted")["key"]])
    service.build(paper)
    edit(paper, "stated with its condition", "stated with a condition")
    with paused_build(paper, monkeypatch, typeset, "run_latexmk"):
        soon(service.post, paper, claim, "user", "", "ok")
        soon(service.post, paper, other, "user", "", "ok")
        assert "note" not in soon(service.reply, paper, other, "thanks")
        assert (shown(paper, claim)["turn"], len(builder.versions(paper))) == ("closed", 2)
    entry = store.issues(paper)[claim]["entries"][-1]
    assert (entry["version"], entry["rev"]) == (1, seen)
    assert (shown(paper, claim)["turn"], shown(paper, claim)["changed"]) == ("user", True)
    assert shown(paper, other)["turn"] == "closed"


def test_the_old_pages_stay_whole_until_the_new_ones_are_shown(paper, monkeypatch):
    service.build(paper)
    old, r = built(paper), loose(paper, key="main.tex:16:1")["rects"][0]
    box: DrawnBox = {"page": 1, "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]}
    image = rendered(paper, old["pdf_sha"]) / old["pages"][0]
    before = image.read_bytes()
    edit(paper, "\\section{Introduction}", "\\section{Introduction}\nA new paragraph.\n\nAnd another one.\n")
    with paused_build(paper, monkeypatch, builder, "photographs"):  # the new pages are typeset and rendered
        assert built(paper) == old and image.read_bytes() == before
        n = soon(service.note, paper, box)
        assert store.issues(paper)[n]["title"] == "The old claim was too strong."
        assert drawn_box(paper, n)["line"] == 16  # of the text the shown page was made from
    new = built(paper)
    assert new["pdf_sha"] != old["pdf_sha"] and image.read_bytes() == before  # an open page may still ask for it
    edit(paper, "The paper ends here", "The paper stops here")
    service.build(paper)
    assert shown(paper, n)["rects"][0]["y"] > r["y"] + 0.01
    service.build(paper)  # nothing changed: the rendering before the shown one is still there
    assert len(list((paper.cache / "renders").iterdir())) == 2


def test_two_builds_of_a_project_run_one_after_the_other(paper, monkeypatch):
    run, running = typeset.run_latexmk, []

    def watched(*args):
        running.append(1)
        assert sum(running) == 1
        error = run(*args)
        running.append(-1)
        return error

    monkeypatch.setattr(typeset, "run_latexmk", watched)
    with ThreadPoolExecutor(3) as pool:
        out = list(pool.map(service.build, [paper] * 3))
    assert [o["version"] for o in out] == [1, 1, 1] and running == [1, -1] * 3


def test_a_waiting_build_uses_the_rules_as_they_are_when_it_starts(paper, monkeypatch):
    config.register(paper)
    with ThreadPoolExecutor(1) as pool:
        with paused_build(paper, monkeypatch, typeset, "run_latexmk"):
            waiting = pool.submit(service.build, config.resolve_project(paper.slug))
            soon(service.set_rules, config.resolve_project(paper.slug), PAPER_RULES[:1])
        assert {mark["macro"] for mark in waiting.result()["unassigned"]} == {"deleted"}


def test_a_failed_build_leaves_the_page_as_it_was(paper, claim):
    old, r = built(paper), shown(paper, claim)["rects"][0]
    edit(paper, "The paper ends here", "The \\undefinedmacro paper ends here")
    with pytest.raises(BuildError, match="Undefined control sequence"):
        service.build(paper)
    assert built(paper) == old and (rendered(paper, old["pdf_sha"]) / old["pages"][0]).exists()
    n = service.note(paper, {"page": 1, "x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]})
    assert drawn_box(paper, n)["line"] == 16
    service.post(paper, claim, "user", "", "ok")
    assert store.issues(paper)[claim]["entries"][-1]["version"] == 1
    edit(paper, "\\undefinedmacro ", "")
    service.build(paper)
    assert shown(paper, claim)["turn"] == "closed"


def test_a_failed_build_names_the_files_of_the_document(paper):
    edit(paper, "\\maketitle", "\\maketitle \\undefinedmacro ")
    with pytest.raises(BuildError) as failure:
        service.build(paper)
    assert "\nmain.tex:10: Undefined control sequence" in str(failure.value)
    assert str(paper.cache) not in str(failure.value)


def test_a_failed_build_says_what_a_package_said(paper):
    said = "\\PackageError{own}{A font is missing\\MessageBreak Install it}{}"
    (paper.source / "own.sty").write_text(f"\\ProvidesPackage{{own}}\n{said}\n", encoding="utf-8")
    edit(paper, "\\begin{document}", "\\usepackage{own}\n\\begin{document}")
    with pytest.raises(BuildError, match=r"own\.sty:2: Package own Error: A font is missing\n\(own\) +Install it"):
        service.build(paper)


# ---- what a document may do while it is typeset ----


def test_a_folder_whose_file_is_input_later_is_not_written_to(paper):
    part = paper.source / "parts" / "one.tex"
    part.parent.mkdir()
    part.write_text("One \\revised{marked} line.\n", encoding="utf-8")
    service.build(paper)
    edit(paper, "\\maketitle", "\\maketitle \\input{parts/one}")
    service.build(paper)
    assert part.read_text(encoding="utf-8") == "One \\revised{marked} line.\n"
    assert "\\trpos" in (paper.work / "parts" / "one.tex").read_text(encoding="utf-8")


def test_files_outside_the_folder_are_not_changed(paper):
    shared = paper.source.parent / "shared"
    shared.mkdir()
    (shared / "s.tex").write_text("A \\revised{shared} text.\n", encoding="utf-8")
    (shared / "link").symlink_to(paper.source)
    edit(paper, "\\maketitle", f"\\maketitle \\input{{{shared.as_posix()}/s.tex}}")
    service.build(paper)
    edit(paper, f"{shared.as_posix()}/s.tex", "../shared/s.tex")
    with pytest.raises(BuildError, match="Files above the document's folder"):
        service.build(paper)
    assert (shared / "s.tex").read_text(encoding="utf-8") == "A \\revised{shared} text.\n"
    link = shared / "link"
    assert link.is_symlink() and link.samefile(paper.source) and len(list(shared.iterdir())) == 2


def writes(path):
    """A latexmk configuration that leaves a file behind."""
    return f"open(my $file, '>', '{path.as_posix()}');\n"


@pytest.mark.parametrize("name", typeset.RC_FILES)
def test_the_documents_own_latexmkrc_runs_only_if_the_user_trusts_it(paper, tmp_path, name):
    (paper.source / name).write_text(writes(tmp_path / "ran"), encoding="utf-8")
    service.build(paper)
    assert not (tmp_path / "ran").exists()
    edit(paper, "\\maketitle", "\\maketitle \\undefinedmacro")
    with pytest.raises(BuildError, match=f"own {name} was not used"):
        service.build(paper)
    edit(paper, " \\undefinedmacro", "")
    assert cli.main(["trust", str(paper.dir)]) == 0
    edit(paper, "The paper ends here", "The paper ends there")
    service.build(paper)
    assert (tmp_path / "ran").exists()


def test_a_configuration_the_document_wrote_itself_is_not_run(paper, tmp_path):
    service.build(paper)
    (paper.work / "latexmkrc").write_text(writes(tmp_path / "ran"), encoding="utf-8")
    edit(paper, "The paper ends here", "The paper ends there")
    service.build(paper)
    assert not (tmp_path / "ran").exists()


def typesetters():
    """The programs that typeset something now, by their process numbers."""
    if sys.platform == "win32":
        listed = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
        rows = [(row[1], "", row[0]) for row in csv.reader(listed.splitlines()) if len(row) > 1]
    else:
        listed = subprocess.run(["ps", "-A", "-o", "pid=,stat=,comm="], capture_output=True, text=True).stdout
        rows = [line.split(None, 2) for line in listed.splitlines()]
    return {pid for pid, state, name in rows if re.search("latex|perl", name) and state[:1] != "Z"}  # Z: it has ended


def test_a_build_without_an_end_is_stopped(paper, monkeypatch):
    monkeypatch.setattr(util, "TIME_LIMIT", 3)
    edit(paper, "\\maketitle", "\\maketitle \\def\\again{\\again}\\again")
    before = typesetters()
    with ThreadPoolExecutor(1) as pool:
        build = pool.submit(service.build, paper)
        while not (started := typesetters() - before) and not build.done():
            time.sleep(0.05)
        with pytest.raises(BuildError, match="was stopped"):
            build.result()
    assert started and not typesetters() - before


def test_the_service_stops_at_once_during_a_build(paper):
    edit(paper, "\\maketitle", "\\maketitle \\def\\again{\\again}\\again")
    config.register(paper)
    port = free_port()
    windows = sys.platform == "win32"  # where only a group of its own can be sent such a signal
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    cmd = [sys.executable, "-m", "stet.cli", "serve", "--port", str(port)]
    before = typesetters()
    run = subprocess.Popen(cmd, stderr=subprocess.PIPE, creationflags=flags)
    build = urllib.request.Request(f"http://127.0.0.1:{port}/p/{paper.slug}/build", b"{}")
    with ThreadPoolExecutor() as pool:

        def ask() -> int:
            for _ in range(100):  # until the service listens
                try:
                    return urllib.request.urlopen(build, timeout=60).status
                except urllib.error.HTTPError as refused:
                    return refused.code
                except OSError:
                    time.sleep(0.1)
            return 0

        answer = pool.submit(ask)
        while not (started := typesetters() - before) and not answer.done():
            time.sleep(0.05)
        run.send_signal(signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGINT)
        assert (run.wait(timeout=10) == 0 or windows) and answer.result() == 422
    assert started and not typesetters() - before


def test_a_missing_program_is_named(paper, monkeypatch):
    monkeypatch.setattr(typeset, "tool_env", lambda: {"PATH": "/nowhere"})
    monkeypatch.setenv("PATH", "/nowhere")
    with pytest.raises(BuildError, match="latexmk was not found"):
        service.build(paper)
