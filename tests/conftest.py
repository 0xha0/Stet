import os
import shutil
import socket
from pathlib import Path

import pytest

from stet import store
from stet.build import read_data
from stet.config import make_rules
from stet.formats import for_file
from stet.project import Project
from stet.shapes import Box, BuildData
from stet.util import tool_env

FIXTURES = Path(__file__).parent / "fixtures"
PAPER_RULES = [
    {"macro": "deleted", "args": ["removed"], "label": "del"},
    {"macro": "revised", "args": ["added"], "label": "new"},
    {"macro": "accepted", "args": ["added"], "label": "kept"},
]
THESIS_RULES = [
    {"macro": "shan", "args": ["removed"]},
    {"macro": "gai", "args": ["added"]},
    {"macro": "zhu", "args": ["note"]},
]


def needs(program: str, what: str) -> pytest.MarkDecorator:
    """Skip a test where a program is missing; on CI it must be there, so the test fails."""
    missing = not shutil.which(program, path=tool_env()["PATH"])
    return pytest.mark.skipif(missing and not os.environ.get("CI"), reason=f"needs {what}")


needs_poppler = needs("pdftoppm", "poppler")
needs_tex = needs("latexmk", "a TeX installation")


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("STET_HOME", str(tmp_path / "home"))


def free_port() -> int:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


def built(project: Project) -> BuildData:
    """What the last build of a project found out."""
    data = read_data(project)
    assert data
    return data


def drawn_box(project: Project, n: int) -> Box:
    """The box an issue was drawn with."""
    box = store.issues(project)[n]["box"]
    assert box
    return box


def edit(project: Project, old: str, new: str, file: str = "main.tex") -> None:
    """Replace a text in a source file, where it must stand."""
    path = project.source / file
    assert old in path.read_text(encoding="utf-8")
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")


def make_project(tmp_path: Path, name: str, engine: str, rules: list[dict]) -> Project:
    """A project on a private copy of a fixture document."""
    source = tmp_path / f"{name}-src"
    shutil.copytree(FIXTURES / name, source)
    project = Project(tmp_path / name, source, "main.tex", engine, name, make_rules(rules, for_file("main.tex")))
    project.save()
    return project


@pytest.fixture
def paper(tmp_path):
    return make_project(tmp_path, "paper", "pdflatex", PAPER_RULES)


@pytest.fixture
def thesis(tmp_path):
    return make_project(tmp_path, "thesis", "xelatex", THESIS_RULES)


@pytest.fixture
def book(tmp_path):
    return make_project(tmp_path, "book", "pdflatex", [{"macro": "gai", "args": ["added"]}])
