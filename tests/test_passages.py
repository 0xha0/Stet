import time

import pytest

from stet.formats.tex.scan import prose
from stet.marks import line_of
from stet.passages import Edit, find, quote_row
from stet.shapes import Span

OLD = """The first paragraph opens the section and says what it is about.

The method is fast. It needs no training at all. We test it on three graphs.
The last sentence of this paragraph closes it.

Another paragraph follows with its own words.
"""


def follow(quote: str, new: str, *, grow: bool = False, old: str = OLD) -> tuple[Span, str]:
    """What became of a quote of the old text, and what stands at its place in the new one."""
    line = line_of(old, old.index(quote))
    row: Span = {"issue": 1, "file": "main.tex", "macro": None, "text": quote, "line": line}
    row, (start, end) = find(new, row, Edit(old, new, prose), grow=grow)
    return row, new[start:end]


def test_a_quote_goes_where_its_words_go():
    quote = "It needs no training at all."
    above = "Something new.\n\n" * 30 + OLD
    row, there = follow(quote, above)
    assert there == quote and row.get("line") == 63 and not row.get("gone")
    moved = OLD.replace(f" {quote}", "").replace("Another paragraph", f"{quote} Another paragraph")
    assert follow(quote, moved)[0].get("line") == 6


@pytest.mark.parametrize(
    ("was", "now"),
    [
        ("It needs no training at all.", "It needs only a short training on ten graphs."),
        ("It needs no training at all.", "Training is not required."),
        ("three graphs", "five random graphs and two real ones"),
        ("The method is fast.", "In practice our way of doing it takes a second."),
    ],
)
def test_a_reworded_quote_is_followed_to_its_new_words(was, now):
    row, there = follow(was, "A paragraph above.\n\n" + OLD.replace(was, now))
    assert there == row["text"] == now and not row.get("gone")


def test_a_quote_over_paragraphs_is_followed_as_a_whole():
    quote = OLD[OLD.index("The method") : OLD.index(" follows")]
    new = OLD.replace("It needs no training at all.", "It is trained once.\n\nThis takes an hour.")
    assert follow(quote, new)[1] == new[new.index("The method") : new.index(" follows")]


def test_a_quote_stays_with_its_own_copy_of_words_that_stand_twice_in_a_line():
    old = "We train the model on two sets. Then the model is tested, and the model wins.\n"
    second = old.index("the model", 20)
    row = quote_row(1, "main.tex", old, (second, second + 9))
    assert find(old, row, Edit(old, old))[1] == (second, second + 9)
    new = old.replace("We train", "First the model is drawn. We train")
    row, (start, _) = find(new, row, Edit(old, new))
    assert start == second + len(new) - len(old)
    assert find(new, row, Edit(new, new))[1][0] == start


@pytest.mark.parametrize(
    ("was", "now"),
    [
        ("Another paragraph follows with its own words.", "\\input{sections/other}"),
        ("Another paragraph follows with its own words.", "% moved to the appendix"),
        ("needs no training at all. We test it on three graphs.", "takes time."),
    ],
)
def test_what_only_stands_where_a_quote_was_is_not_taken_for_it(was, now):
    quote = "We test it on three graphs." if "graphs" in was else was
    row, there = follow(quote, OLD.replace(was, now))
    assert there == "" and row.get("gone") and row["text"] == quote


def test_the_same_words_elsewhere_do_not_attract_a_quote():
    old = "One graph is small.\n\nA line between the two of them.\n\nOne graph is small. It has ten nodes.\n"
    new = old.replace("One graph is small. It", "One graph is tiny. It")
    row: Span = {"issue": 1, "file": "main.tex", "macro": None, "text": "One graph is small.", "line": 5}
    row, (start, end) = find(new, row, Edit(old, new))
    assert new[start:end] == row["text"] == "One graph is tiny."
    above = "One graph is small.\n\n" + old
    row, (start, _) = find(above, {**row, "text": "One graph is small."}, Edit(old, above))
    assert start == above.rindex("One graph")  # the copy that was added is nearer to the line it had


def test_what_was_added_beside_a_quote_belongs_to_it_while_the_agent_works_on_it():
    quote = "It needs no training at all."
    new = OLD.replace(quote, f"Better still, {quote} This saves hours.")
    assert follow(quote, new)[1] == quote
    assert follow(quote, new, grow=True)[1] == f"Better still, {quote} This saves hours."
    new = OLD.replace("closes it.\n", "closes it.\n\nA new paragraph of another issue.\n")
    assert follow("paragraph closes it.", new, grow=True)[1] == "paragraph closes it."


def test_a_deleted_quote_stands_where_it_was_until_it_is_settled():
    quote = "It needs no training at all."
    new = OLD.replace(f"{quote} ", "")
    row, there = follow(quote, new)
    assert there == "" and row["text"] == quote and row.get("at", "").startswith("We test it")
    longer = "Above.\n\n" + new
    again, (start, end) = find(longer, row, Edit(new, longer))
    assert start == end == longer.index("We test it") and again["text"] == quote
    back, (start, end) = find(OLD, row, Edit(new, OLD))
    assert OLD[start:end] == quote and not back.get("gone")


def test_chinese_text_is_followed_letter_by_letter():
    old = "本文研究移动窃听者。已有方法假定感知正确，这一点不成立。我们给出新的路由方法。\n"
    new = old.replace("已有方法假定感知正确，这一点不成立。", "已有方法要求每次感知都对，实地做不到。")
    assert follow("已有方法假定感知正确，这一点不成立。", new, old=old)[1] == "已有方法要求每次感知都对，实地做不到。"


def test_the_lines_an_edit_touched():
    new = OLD.replace("three graphs", "five graphs") + "\nOne more paragraph.\n"
    assert Edit(OLD, new).changed() == [(3, 3), (8, 8)]


def test_a_long_document_is_followed_quickly():
    old = "\n\n".join(f"Paragraph {i} says something about item {i * 7} of the list." for i in range(4000))
    new = "\n\n".join(old.split("\n\n")[::-1])  # as much changed as can be
    began = time.monotonic()
    quote = "Paragraph 2000 says something"
    assert follow(quote, new, old=old, grow=True)[1] == quote
    one_line = old.replace("\n\n", " ")
    assert follow(quote, one_line, old=old, grow=True)[1] == quote
    row, there = follow(quote, one_line.replace(quote, "This one"), old=old, grow=True)
    assert there == "" and row.get("gone")
    assert time.monotonic() - began < 10
