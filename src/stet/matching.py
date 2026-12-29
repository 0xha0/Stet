"""Which mark of the document, as it reads now, is which of the marks that were stored. This is how a mark keeps its
issue while the author and the agent edit the text."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from difflib import SequenceMatcher

from .marks import Mark
from .shapes import Span

ALIKE = 0.6  # two texts with this share of common letters can be one text, rewritten
CANDIDATES = 5  # comparing letters is slow, so it is done with this many marks for each row: those that share the
# most groups of three letters with it


def assign(
    marks: list[Mark], texts: dict[str, str], spans: list[Span]
) -> tuple[dict[int, int], list[tuple[Span, int]], list[int]]:
    """Find each mark row of `spans` among the marks, and so each mark's issue. The surest way comes first, and each
    way deals with what the ones before it left:
    1. text and order: per file, the rows and the marks are aligned as two sequences;
    2. text alone: the mark moved, or became another kind of mark;
    3. nearly the same text in the same file;
    4. place: rewritten marks that stand between the same neighbours as their rows.
    Returns mark index -> issue, the owned rows no mark answers to (each with the index of the matched mark it
    stood behind), and the owned marks matched by place alone."""
    matching = _Matching(marks, texts, spans)
    matching.by_order()
    matching.by_text()
    matching.by_likeness()
    guessed = matching.by_place()
    owner = {index: n for row, index in matching.met.items() if (n := spans[row]["issue"]) is not None}
    lost = [row for row in matching.left if spans[row]["issue"] is not None]
    orphans = [(spans[row], matching.neighbours(row)[0]) for row in lost]
    return owner, orphans, [index for index in guessed if index in owner]


class _Matching:
    """The rows and the marks that have found each other so far, and those that have not. A row is known by its position
    in the spans, a mark by its index."""

    def __init__(self, marks: list[Mark], texts: dict[str, str], spans: list[Span]) -> None:
        self.spans = spans
        self.marks = {mark.index: mark for mark in marks}
        self.text = {mark.index: mark.plain(texts[mark.file]) for mark in marks}
        self.left = [row for row, span in enumerate(spans) if span.get("macro")]
        self.free = sorted(self.marks)
        self.met: dict[int, int] = {}

    def meet(self, pairs: Iterable[tuple[int, int]]) -> None:
        """Match the pairs of a row and a mark in turn, as far as neither has been matched."""
        left, free = set(self.left), set(self.free)
        for row, index in pairs:
            if row in left and index in free:
                self.met[row] = index
                left.remove(row)
                free.remove(index)
        self.left = [row for row in self.left if row in left]
        self.free = [index for index in self.free if index in free]

    def same_file(self, row: int, index: int) -> bool:
        return self.spans[row]["file"] == self.marks[index].file

    def same_macro(self, row: int, index: int) -> bool:
        return self.spans[row]["macro"] == self.marks[index].macro

    def by_order(self) -> None:
        for file in dict.fromkeys(mark.file for mark in self.marks.values()):
            rows = [row for row in self.left if self.spans[row]["file"] == file]
            indices = [index for index in self.free if self.marks[index].file == file]
            were = [(self.spans[row]["macro"], self.spans[row]["text"]) for row in rows]
            are = [(self.marks[index].macro, self.text[index]) for index in indices]
            for a, b, size in SequenceMatcher(None, were, are, autojunk=False).get_matching_blocks():
                self.meet(zip(rows[a : a + size], indices[b : b + size], strict=True))

    def by_text(self) -> None:
        ways: list[Callable[[int, int], bool]] = [
            lambda row, index: self.same_file(row, index) and self.same_macro(row, index),
            self.same_file,
            self.same_macro,
        ]
        for fits in ways:
            self.meet(
                (row, index)
                for index in self.free
                for row in self.left
                if self.spans[row]["text"] == self.text[index] and fits(row, index)
            )

    def by_likeness(self) -> None:
        groups = {index: _groups(self.text[index]) for index in self.free}
        alike = []
        for row in self.left:
            text = self.spans[row]["text"]
            own = _groups(text)
            in_file = [index for index in self.free if self.same_file(row, index)]
            in_file.sort(key=lambda index: _shared(own, groups[index]), reverse=True)
            for index in in_file[:CANDIDATES]:
                ratio = SequenceMatcher(None, text, self.text[index]).ratio()
                if ratio >= ALIKE:
                    alike.append((ratio, row, index))
        alike.sort(reverse=True)
        self.meet((row, index) for _, row, index in alike if self.same_macro(row, index))
        self.meet((row, index) for _, row, index in alike)

    def neighbours(self, row: int) -> tuple[int, int]:
        """The matched marks that stand nearest before and after a row in its file."""
        near = [(other, index) for other, index in self.met.items() if self.same_file(row, index)]
        before = max((index for other, index in near if other < row), default=-1)
        after = min((index for other, index in near if other > row), default=len(self.marks))
        return before, after

    def by_place(self) -> list[int]:
        """Where as many rows as marks of one macro stand between two neighbours, they are the same ones."""
        gaps: dict[tuple[str, str | None, int, int], list[int]] = {}
        for row in self.left:
            gaps.setdefault((self.spans[row]["file"], self.spans[row]["macro"], *self.neighbours(row)), []).append(row)
        guessed: list[int] = []
        for (file, macro, before, after), rows in gaps.items():
            between = [index for index in self.free if before < index < after]
            same = [i for i in between if (self.marks[i].file, self.marks[i].macro) == (file, macro)]
            if len(same) == len(rows):
                self.meet(zip(rows, same, strict=True))
                guessed += same
        return guessed


def _groups(text: str) -> set[str]:
    """Every group of three letters in a text."""
    return {text[i : i + 3] for i in range(max(1, len(text) - 2))}


def _shared(a: set[str], b: set[str]) -> float:
    return 2 * len(a & b) / (len(a) + len(b))
