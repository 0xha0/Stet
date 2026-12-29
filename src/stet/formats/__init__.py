"""The kinds of documents Stet can review. To add one, write a `Format` (see base.py) and list it here."""

from __future__ import annotations

import re
from pathlib import Path

from ..errors import Refused
from ..util import inside
from .base import Format, Place, Typeset
from .tex import Tex

__all__ = ["FORMATS", "Format", "Place", "Typeset", "for_file"]

FORMATS: list[Format] = [Tex()]


def for_file(root: str) -> Format:
    """The format of a document, told by the name of its main file. The name can come from a project that arrived with
    somebody else's document, and it goes to the program that typesets it: latexmk reads options and hands names to a
    shell."""
    if not inside(root) or root.startswith("-") or re.search(r"[`\"$%\\\x00-\x1f]", root):
        raise Refused(f"{root!r} cannot be the main file: give its path inside the document's folder")
    for form in FORMATS:
        if Path(root).suffix.lower() in form.suffixes:
            return form
    known = ", ".join(suffix for form in FORMATS for suffix in form.suffixes)
    raise Refused(f"Stet cannot read {root!r}; the main file must end in one of: {known}")
