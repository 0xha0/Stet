import random
import time

from stet import matching
from stet.config import make_rules
from stet.formats import for_file
from stet.formats.tex.scan import scan_marks

RULES = make_rules(
    [{"macro": "revised", "args": ["added"]}, {"macro": "accepted", "args": ["added"]}], for_file("main.tex")
)


def scan(files: dict[str, str]):
    marks = [mark for rel, text in files.items() for mark in scan_marks(text, RULES, rel)]
    for index, mark in enumerate(marks):
        mark.index = index
    return marks


def rows(files, owner):
    return [
        {"issue": owner[m.index], "file": m.file, "macro": m.macro, "text": m.text(files[m.file])}
        for m in scan(files)
        if m.index in owner
    ]


def assign(source, spans):
    files = source if isinstance(source, dict) else {"main.tex": source}
    owner, orphans, guessed = matching.assign(scan(files), files, spans)
    return owner, [(row["issue"], behind) for row, behind in orphans], guessed


def test_marks_keep_their_issue_through_edits():
    old = {"main.tex": r"\revised{alpha beta gamma} x \revised{delta epsilon zeta} y \revised{eta theta iota}"}
    spans = rows(old, {0: 1, 1: 2, 2: 3})
    moved = r"\revised{eta theta iota} y \revised{alpha beta gamma, extended} x \accepted{delta epsilon zeta}"
    assert assign(moved, spans) == ({0: 3, 1: 1, 2: 2}, [], [])


def test_a_mark_moved_to_another_file_keeps_its_issue():
    spans = rows({"a.tex": r"\revised{a sentence that moves}", "b.tex": r"\revised{one that stays}"}, {0: 1, 1: 2})
    assert assign({"a.tex": "plain", "b.tex": r"\revised{one that stays} \revised{a sentence that moves}"}, spans)[
        0
    ] == {0: 2, 1: 1}


def test_a_rewritten_mark_is_followed_by_its_place():
    old = {"main.tex": r"\revised{first one} \revised{the middle sentence} \revised{last one}"}
    rewritten = r"\revised{first one} \revised{completely different words} \revised{last one}"
    assert assign(rewritten, rows(old, {0: 1, 1: 2, 2: 3})) == ({0: 1, 1: 2, 2: 3}, [], [1])


def test_a_deleted_mark_leaves_an_orphan_and_a_new_mark_stays_free():
    spans = rows({"main.tex": r"\revised{first one} \revised{second one}"}, {0: 1, 1: 2})
    assert assign(r"\revised{first one} plain", spans) == ({0: 1}, [(2, 0)], [])
    assert assign(r"\revised{first one} \revised{second one} \revised{brand new text here}", spans) == (
        {0: 1, 1: 2},
        [],
        [],
    )


def test_marks_with_the_same_text_keep_their_own_issues():
    files = {"main.tex": r"\revised{their} a \revised{other words} b \revised{their} c \revised{their}"}
    spans = [
        row | {"issue": issue}
        for row, issue in zip(rows(files, {0: 0, 1: 0, 2: 0, 3: 0}), [None, None, 7, None], strict=True)
    ]
    assert assign(files, spans) == ({2: 7}, [], [])
    longer = r"\revised{new at the start} \revised{their} a \revised{other words} b \revised{their} c \revised{their}"
    assert assign(longer, spans) == ({3: 7}, [], [])


def test_many_rewritten_marks_are_matched_in_seconds():
    words = "the value of each channel holds under this bound and we show that a node needs less".split()  # noqa: SIM905
    order = random.Random(1)
    sentences = [" ".join(order.choices(words, k=25)) for _ in range(200)]
    old: dict[str, str] = {"main.tex": " ".join(f"\\revised{{{sentence}}}" for sentence in sentences)}
    new: dict[str, str] = {"main.tex": " ".join(f"\\revised{{Now {sentence[:-12]}}}" for sentence in sentences)}
    began = time.monotonic()
    owner, orphans, _ = matching.assign(scan(new), new, rows(old, {i: i for i in range(200)}))
    assert owner == {i: i for i in range(200)} and not orphans and time.monotonic() - began < 8


def test_quote_rows_take_no_part_in_matching_marks():
    spans = [{"issue": 9, "file": "main.tex", "macro": None, "text": "first one"}]
    assert assign(r"\revised{first one}", spans) == ({}, [], [])
