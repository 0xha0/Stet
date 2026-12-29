import sys
import time

import pytest

from stet import util
from stet.errors import BuildError

STARTS_OTHERS = """import os, time
for _ in range(400):
    if not os.fork():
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
