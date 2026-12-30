"""A review project: where a document lives, how it is built, and how its author marks changes."""

from __future__ import annotations

import contextlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .shapes import Role
from .util import write_file

PROJECT_FILE = "project.toml"


@dataclass(frozen=True)
class Rule:
    """One way the author marks text: a macro and the role of each of its arguments."""

    macro: str
    args: tuple[Role, ...]
    label: str = ""


@dataclass
class Project:
    dir: Path  # holds project.toml, the event log, the spans and the cache
    source: Path  # root directory of the document
    root: str  # main file, relative to source
    engine: str  # what typesets it: one of the engines of its format
    title: str = ""
    rules: list[Rule] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return re.sub(r"[^a-z0-9]+", "-", self.source.name.lower()).strip("-") or "doc"

    @property
    def cache(self) -> Path:
        return self.dir / "cache"

    @property
    def work(self) -> Path:
        """The copy of the document that is typeset."""
        return self.cache / "build"

    @property
    def stem(self) -> str:
        return Path(self.root).stem

    def save(self) -> None:
        source = str(self.source)
        with contextlib.suppress(ValueError):  # it is on another drive of Windows
            near = Path(os.path.relpath(self.source, self.dir)).as_posix()
            source = source if near.startswith("../..") else near
        lines = [
            f"title = {json.dumps(self.title, ensure_ascii=False)}",
            f"source = {json.dumps(source, ensure_ascii=False)}",
            f"root = {json.dumps(self.root, ensure_ascii=False)}",
            f"engine = {json.dumps(self.engine)}",
        ]
        for rule in self.rules:
            lines += ["", "[[mark]]", f"macro = {json.dumps(rule.macro)}", f"args = {json.dumps(list(rule.args))}"]
            lines.append(f"label = {json.dumps(rule.label, ensure_ascii=False)}")
        write_file(self.dir / PROJECT_FILE, ("\n".join(lines) + "\n").encode("utf-8"))
        if not (self.dir / ".gitignore").exists():
            write_file(self.dir / ".gitignore", b"cache/\n.lock\n")
