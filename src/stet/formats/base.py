"""What Stet needs to know about a kind of document. Everything else in Stet works through this interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..marks import Mark
from ..project import Project, Rule
from ..shapes import Rect, SpanRect, ViewerName

Place = tuple[str, int, int]  # a file of the document, and the offsets of a span in its text


@dataclass
class Typeset:
    """A typeset document, every page of one size."""

    pdf: Path
    rects: dict[str, list[SpanRect]]  # by span: "m<index>" for a mark, "q<key>" for a quote
    figures: list[Rect] = field(default_factory=list)  # the rectangles of included graphics
    unplaced: list[str] = field(default_factory=list)  # the spans whose place could not be told
    beside_pdf: dict[str, Path] = field(default_factory=dict)  # by suffix: files `locate` finds under the PDF's name


class Format(ABC):
    """One kind of document: how its sources are read, how its author marks text, and how it is typeset."""

    suffixes: tuple[str, ...]  # of a main file in this format
    engines: tuple[str, ...]  # the programs that can typeset it, the usual one first
    viewer: ViewerName = "pages"  # what the page shows it with: a name in frontend/src/review/viewers.ts

    @abstractmethod
    def mark_name(self, written: str) -> str:
        """The name of a mark rule as `marks` compares it, from the way a person or an agent wrote it."""

    @abstractmethod
    def survey(self, project: Project) -> dict[str, Any]:
        """What an agent should see of a new document before it proposes mark rules."""

    @abstractmethod
    def read(self, project: Project) -> dict[str, str]:
        """Text of every source file, in reading order, by its path relative to the document's folder."""

    @abstractmethod
    def marks(self, text: str, rules: list[Rule], file: str = "") -> list[Mark]:
        """Every place of the text that a rule describes, in source order."""

    def prose(self, passage: str) -> str:
        """A passage of the text without what is never printed, such as comments."""
        return passage

    @abstractmethod
    def typeset(
        self, project: Project, texts: dict[str, str], marks: list[Mark], quotes: dict[int, Place], trusted: bool
    ) -> Typeset:
        """Typeset a copy of the document in `project.work` and tell where its marks and quotes stand. The document
        itself is only read. Programs that the document brings along run only if it is `trusted`."""

    @abstractmethod
    def locate(self, project: Project, pdf: Path, page: int, x: float, y: float) -> tuple[str, int]:
        """Source file and line printed at a point of a page, in PDF points from its top left; ('', 0) if unknown."""

    @abstractmethod
    def source_span(self, text: str, line: int, printed: str) -> tuple[tuple[int, int], str] | None:
        """The offsets of the source that was typeset as `printed`, near `line` of the text, and the printed words it
        accounts for, without the halves of words that a box cut; None if it cannot be told."""
