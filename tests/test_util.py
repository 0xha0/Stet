import sys
import time

import pytest

from stet import util
from stet.errors import BuildError

STARTS_OTHERS = """import os, subprocess, sys, time
for _ in range(400):
    if sys.platform == "win32":
        subprocess.Popen(["ping", "-n", "20", "127.0.0.1"], stdout=sys.stdout)
    elif not os.fork():
        os.execvp("sleep", ["sleep", "20"])
    time.sleep(0.0005)"""


def test_no_program_outlives_the_run_that_started_it(monkeypatch):
    """Also one that is just being started when the run ends. It would keep the run waiting for its output."""
    monkeypatch.setattr(util, "TIME_LIMIT", 0.2)
    began = time.monotonic()
    for _ in range(12):
        with pytest.raises(BuildError, match="was stopped after"):
            util.run_tool([sys.executable, "-c", STARTS_OTHERS])
    assert time.monotonic() - began < 18


def test_the_lines_a_program_wrote_end_the_same_everywhere():
    run = util.run_tool([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'Input:a.tex\\r\\nLine:3\\r\\n')"])
    assert util.printed(run) == "Input:a.tex\nLine:3\n"


def test_a_path_stays_in_its_folder_or_not():
    assert util.inside("a/b.tex") and util.inside("a/../b.tex") and util.inside("..a.tex")
    assert not any(map(util.inside, ("../a.tex", "a/../../b.tex", "/a.tex")))
    if sys.platform == "win32":
        assert not any(map(util.inside, ("C:/a.tex", "C:a.tex", "//host/share/a.tex", "a\\..\\..\\b.tex")))


def test_a_file_in_a_folder_is_named_as_in_a_document(tmp_path):
    assert util.path_in(tmp_path, tmp_path / "a" / "b.tex") == "a/b.tex"
    assert util.path_in(tmp_path, tmp_path.parent / "b.tex") is None
    if sys.platform == "win32":
        assert util.path_in(tmp_path, "Q:/b.tex") is None
