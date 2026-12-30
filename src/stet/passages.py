"""Where a passage of the document stands now: found by its words, or, once they were edited, followed from the last
version of its file to what the edit put in their place."""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections.abc import Callable
from difflib import Match, SequenceMatcher
from functools import cached_property

from .marks import line_of
from .shapes import Span
from .util import sha1

SURE = 3  # so many words in a row that stayed tell a place; fewer can be alike by chance
CONTEXT = 5  # lines that stayed, on both sides of an edited passage, among which its words are compared
WORK = 30_000_000  # pairs of words to compare at most; in a longer stretch only the quote's own words are looked for
WORD = re.compile(r"\\[A-Za-z@]+|[A-Za-z0-9]+|\S")  # a command, a word, or one letter of a script without word breaks
LINE = re.compile(r"[^\s].*")  # what a line holds, if it is not blank
BLANK_LINE = re.compile(r"\n[ \t]*\n")
Range = tuple[int, int]
Words = tuple[list[Range], list[Range], list[Match]]  # their places in both versions, and the runs that stayed


def occurrences(text: str, quote: str) -> list[Range]:
    """Every place of a quote, however its lines are broken now."""
    return [m.span() for m in _with_any_breaks(quote).finditer(text)]


def _with_any_breaks(quote: str) -> re.Pattern[str]:
    """A pattern for the words of a quote with any space between them, but a blank line only where it has one."""
    parts = re.split(r"(\s+)", quote.strip())
    one_break = r"(?:[^\S\n]+(?:\n[^\S\n]*)?|\n[^\S\n]*)"  # each space can match in one way only: a long quote is quick
    gaps = [r"\s+" if gap.count("\n") > 1 else one_break for gap in parts[1::2]]
    words = [re.escape(word) for word in parts[::2]]
    return re.compile("".join(word + gap for word, gap in zip(words, [*gaps, ""], strict=True)) or r"(?!)")


def nearest(text: str, places: list[Range], line: int) -> Range:
    """The place nearest to a line; the first one if the line is not known."""
    if not line:
        return places[0]
    ends = [m.start() for m in re.finditer("\n", text)]
    return min(places, key=lambda place: abs(bisect_left(ends, place[0]) + 1 - line))


def quote_row(issue: int | None, file: str, text: str, place: Range) -> Span:
    """The row for what stands at a place of a file."""
    start, end = place
    line = line_of(text, start)
    return {
        "issue": issue,
        "file": file,
        "macro": None,
        "text": text[start:end],
        "line": line,
        "start": start,
        "of": sha1(text),
    }


def point_row(row: Span, text: str, at: int) -> Span:
    """The row of a quote that has no text in the file: it stands in front of the words that follow."""
    follows = text[at : at + 200].strip()[:60].split("\n")[0]
    line = line_of(text, at)
    return {**row, "gone": bool(row["text"]), "at": follows, "line": line, "start": at, "of": sha1(text)}


def settled(row: Span) -> Span:
    """The row of a quote whose text was deleted on purpose: it is no longer missed."""
    return {**row, "text": "", "gone": False}


def lost(row: Span) -> Span:
    """The row of a quote whose file is no longer part of the document."""
    return {**row, "gone": True}


def _point(text: str, row: Span) -> int:
    """Where a quote without text of its own stands: in front of the words that followed it, else at its line."""
    line = row.get("line", 0)
    if places := occurrences(text, row.get("at", "")):
        return nearest(text, places, line)[0]
    starts = [0, *(m.end() for m in re.finditer("\n", text))]
    return starts[max(1, min(line, len(starts))) - 1]  # the last line if the file is shorter now


def find(text: str, row: Span, edit: Edit | None, *, grow: bool = False) -> tuple[Span, Range]:
    """A quote as it reads in this text, and its place. `edit`: from the text that the row was written for to this one,
    if that is known. `grow`: what was added right beside the quote belongs to it."""
    gone, line = row.get("gone", False), row.get("line", 0)
    if edit and edit.old == text and "start" in row:
        return row, (row["start"], row["start"] + (0 if gone else len(row["text"])))
    now = occurrences(text, row["text"])
    then = occurrences(edit.old, row["text"]) if edit else []
    if edit and then and not gone:
        start = row["start"] if "start" in row else nearest(edit.old, then, line)[0]
        stood = start, start + len(row["text"])
        followed = edit.follow(*stood, grow=grow)
        if not grow:
            followed = next((place for place in now if _within(place, followed)), followed)
        place, at = _choose(edit, now, len(then), stood, followed), followed[1]
    else:
        place = nearest(text, now, line) if len(now) > len(then) else None
        at = _point(text, row)
    if place is None:
        return point_row(row, text, at), (at, at)
    return quote_row(row["issue"], row["file"], text, place), place


def _within(inner: Range, outer: Range) -> bool:
    return outer[0] <= inner[0] and inner[1] <= outer[1]


def _choose(edit: Edit, now: list[Range], before: int, stood: Range, followed: Range) -> Range | None:
    """The place of a quote among those where its words stand now and the one its old place leads to. It moved if the
    words stand as often as before, but not there; it was reworded if they stand less often; or it is gone."""
    if any(_within(place, followed) for place in now):
        return followed
    if now and len(now) >= before:
        return min(now, key=lambda place: abs(place[0] - followed[0]))
    return followed if _reworded(edit, stood, followed) else None


def _reworded(edit: Edit, stood: Range, followed: Range) -> bool:
    """Whether a passage became what its old place leads to, and not just gave way to it: the two share a word, or
    stand between the same words."""
    were, are = (_typeset_words(edit.prose(text)) for text in (edit.old[slice(*stood)], edit.new[slice(*followed)]))
    return bool(are) and (bool(were & are) or _beside(edit.old, *stood) == _beside(edit.new, *followed))


def _typeset_words(prose: str) -> set[str]:
    return {word for word in WORD.findall(prose) if word.isalnum()}


def _beside(text: str, start: int, end: int) -> tuple[list[str], list[str]]:
    """The word before a passage and the one after it."""
    return WORD.findall(text[max(0, start - 80) : start])[-1:], WORD.findall(text[end : end + 80])[:1]


class Edit:
    """What was done to a file between two versions of it. `prose`: takes out of a passage what is never printed."""

    def __init__(self, old: str, new: str, prose: Callable[[str], str] = str) -> None:
        self.old, self.new, self.prose = old, new, prose
        self._matched: dict[tuple[Range, Range], Words] = {}

    @cached_property
    def _lines(self) -> tuple[list[int], list[int], SequenceMatcher]:
        """Where the lines of both versions start, with the end of the text last, and which of them stayed. Blank
        lines are left out: they are all alike, and tell nothing."""
        old, new = ([m.span() for m in LINE.finditer(text)] for text in (self.old, self.new))
        were, are = [self.old[a:b].rstrip() for a, b in old], [self.new[a:b].rstrip() for a, b in new]
        same = SequenceMatcher(None, were, are, autojunk=False)
        return [*(a for a, _ in old), len(self.old)], [*(a for a, _ in new), len(self.new)], same

    @cached_property
    def _stayed(self) -> list[Match]:
        """The runs of lines that stayed and are long enough to tell a place."""
        old, _, same = self._lines
        runs = same.get_matching_blocks()
        return [run for run in runs if len(WORD.findall(self.old, old[run.a], old[run.a + run.size])) >= SURE]

    def _words(self, old: Range, new: Range) -> Words:
        """The words of a stretch in both versions, and the runs of them that stayed. Passages beside one another ask
        for the same stretch."""
        if (old, new) not in self._matched:
            were = [m.span() for m in WORD.finditer(self.old, *old)]
            are = [m.span() for m in WORD.finditer(self.new, *new)]
            words = [self.old[a:b] for a, b in were], [self.new[a:b] for a, b in are]
            if len(were) * len(are) > WORK:
                runs = []
            elif words[0] == words[1]:
                runs = [Match(0, 0, len(were))]
            else:
                runs = SequenceMatcher(None, *words, autojunk=False).get_matching_blocks()
            runs = [
                run
                for run in runs
                if run.size >= SURE or run.size and (_at_start(run) or _at_end(run, len(were), len(are)))
            ]
            self._matched[old, new] = were, are, runs
        return self._matched[old, new]

    def follow(self, start: int, end: int, *, grow: bool = False) -> Range:
        """What stands now where old[start:end] stood. An end of it whose words stayed is found by them; one that was
        reworded reaches to the nearest words beside it that stayed. The range is empty if nothing tells it. `grow`:
        with what was added right beside it in its paragraph."""
        if self.old == self.new:
            return start, end
        old, new = self._around(start, end)
        were, are, runs = self._words(old, new)
        first, last = sum(b <= start for _, b in were), sum(a < end for a, _ in were) - 1
        if last < first or not runs:
            return new[0], new[0]
        lo, hi = _first(runs, first), _last(runs, last, len(are))
        if lo > hi:
            at = are[lo][0] if lo < len(are) else new[1]
            return at, at
        left, right = are[lo][0], are[hi][1]
        return self._grown(are, runs, (first, last), (left, right)) if grow else (left, right)

    def _around(self, start: int, end: int) -> tuple[Range, Range]:
        """The lines of a passage in both versions, with a few beside them that stayed."""
        old, new, _ = self._lines
        first, last = (max(0, bisect_right(old, at) - 1) for at in (start, max(start, end - 1)))
        a = b = 0
        for run in self._stayed:
            if run.a < first:
                a = max(run.a, min(run.a + run.size, first) - CONTEXT)
                b = run.b + a - run.a
        c, d = len(old) - 1, len(new) - 1
        for run in reversed(self._stayed):
            if run.a + run.size > last + 1:
                c = min(run.a + run.size, max(run.a, last + 1) + CONTEXT)
                d = run.b + c - run.a
        return (old[a], old[c]), (new[b], new[d])

    def _grown(self, are: list[Range], runs: list[Match], passage: Range, place: Range) -> Range:
        """A place with what was added between it and its neighbours, up to a blank line."""
        (first, last), (left, right) = passage, place
        before, after = _met(runs, first - 1), _met(runs, last + 1)
        if before is not None:
            added = self.new[are[before][1] : left]
            blank = max((m.end() for m in BLANK_LINE.finditer(added)), default=0)
            left -= len(added[blank:].lstrip())
        if after is not None:
            added = self.new[right : are[after][0]]
            right += len(BLANK_LINE.split(added, maxsplit=1)[0].rstrip())
        return left, right

    def changed(self) -> list[Range]:
        """The lines of the new version that are not in the old one: first and last of each stretch, counted from 1."""
        _, new, same = self._lines
        stretches = [(lo, hi - 1) for kind, _, _, lo, hi in same.get_opcodes() if kind != "equal" and lo < hi]
        return [(line_of(self.new, new[lo]), line_of(self.new, new[hi])) for lo, hi in stretches]


def _at_start(run: Match) -> bool:
    return run.a == run.b == 0


def _at_end(run: Match, olds: int, news: int) -> bool:
    return run.a + run.size == olds and run.b + run.size == news


def _met(runs: list[Match], i: int) -> int | None:
    """Where word i of the old version is in the new one, if it stayed."""
    return next((run.b + i - run.a for run in runs if run.a <= i < run.a + run.size), None)


def _first(runs: list[Match], first: int) -> int:
    """The first word of what became of a passage that began with word `first`."""
    met = _met(runs, first)
    return met if met is not None else max((run.b + run.size for run in runs if run.a < first), default=0)


def _last(runs: list[Match], last: int, news: int) -> int:
    """The last word of what became of a passage that ended with word `last`."""
    met = _met(runs, last)
    return met if met is not None else min((run.b for run in runs if run.a > last), default=news) - 1
