"""A mark: one place of the source that its author singled out, whatever the format writes it with."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .shapes import Role, Side


@dataclass
class Mark:
    file: str  # relative to the source root
    macro: str
    label: str
    start: int  # offsets of the whole call in the file text
    end: int
    line: int  # 1-based
    end_line: int
    segs: list[tuple[Role, int, int]]  # (role, start, end) of each brace argument's content
    index: int = 0  # position among the marks of the whole document

    @property
    def key(self) -> str:
        return f"{self.file}:{self.line}:{self.index}"

    @property
    def role(self) -> Role:
        roles = {role for role, _, _ in self.segs if role != "skip"}
        return roles.pop() if len(roles) == 1 else "mixed"

    def text(self, source: str, role: Role | None = None) -> str:
        """The marked text: of one role, or of every role but `skip`."""
        wanted = [source[a:b] for r, a, b in self.segs if (r == role if role else r != "skip")]
        return (" " if role is None else "").join(wanted)

    def plain(self, source: str) -> str:
        """The marked text with single spaces, which is how spans.json keeps it."""
        return " ".join(self.text(source).split())


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def splice(text: str, marks: list[Mark], keep: Side) -> str:
    """The text with each mark replaced by its arguments of one role."""
    parts, last = [], 0
    for mark in marks:
        parts += [text[last : mark.start], mark.text(text, keep)]
        last = mark.end
    return "".join([*parts, text[last:]])


def resolve(text: str, marks: list[Mark], keep: Side) -> str:
    """The text as it reads on one side of its changes: keep="removed" before them, "added" after."""
    return re.sub(r"[ \t]+", " ", splice(text, marks, keep)).strip()
