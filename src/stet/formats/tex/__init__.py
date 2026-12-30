"""LaTeX: marks are calls of macros, latexmk typesets, and SyncTeX leads from the page back to the source."""

from __future__ import annotations

from ..base import Format
from . import scan
from . import typeset as latexmk


class Tex(Format):
    suffixes = (".tex", ".ltx")
    engines = tuple(latexmk.ENGINES)

    mark_name = staticmethod(scan.macro_name)
    survey = staticmethod(scan.survey)
    read = staticmethod(scan.read)
    marks = staticmethod(scan.scan_marks)
    prose = staticmethod(scan.prose)
    typeset = staticmethod(latexmk.typeset)
    locate = staticmethod(latexmk.locate)
    source_span = staticmethod(scan.source_span)
