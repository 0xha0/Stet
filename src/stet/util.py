"""Small file and process helpers shared by the modules."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import posixpath
import shutil
import signal
import subprocess
import threading
import time
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .errors import BuildError, Refused

TIME_LIMIT = 600  # seconds one run of a program may take
STOPPED = "Stet was stopped while it typeset the document"
TOOL_DIRS = ("/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin")
KILL_TRIES = 20
_RUNNING: set[int] = set()  # process groups of the programs that run now
_STOPPED = threading.Event()  # set when the service goes down
_THREADS: dict[str, threading.RLock] = {}
_HELD: dict[str, int] = {}


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except ValueError as exc:
        raise Refused(f"{path} is damaged: it does not hold JSON") from exc


def write_file(path: Path, content: bytes) -> None:
    """Replace the file in one step: a reader never sees half of it, and a full disk leaves the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f".{path.name}.{uuid.uuid4().hex}")
    try:
        new.write_bytes(content)
        if path.exists():
            shutil.copymode(path, new)
        new.replace(path)
    finally:
        new.unlink(missing_ok=True)


def write_json(path: Path, value: Any) -> None:
    write_file(path, (json.dumps(value, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))


def encoding_of(source: bytes) -> str:
    """How to read a source file: as UTF-8, or else as Latin-1, which keeps every byte of any other encoding."""
    try:
        source.decode("utf-8")
    except UnicodeDecodeError:
        return "latin-1"
    return "utf-8"


def encoded_for(path: Path, text: str) -> bytes:
    """A text in the encoding of the file it comes from; in UTF-8 if that has changed meanwhile."""
    try:
        return text.encode(encoding_of(path.read_bytes()))
    except (FileNotFoundError, UnicodeEncodeError):
        return text.encode("utf-8")


@contextmanager
def hold(path: Path) -> Generator[None]:
    """Hold a lock across threads, and across processes through the lock file at `path`."""
    key = str(path)
    with _THREADS.setdefault(key, threading.RLock()):
        if _HELD.get(key):  # an operation that calls another already holds it
            yield
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            _HELD[key] = 1
            try:
                yield
            finally:
                _HELD[key] = 0


def sha1(data: str | bytes) -> str:
    return hashlib.sha1(data.encode() if isinstance(data, str) else data).hexdigest()


def tool_env() -> dict[str, str]:
    """The environment with the usual TeX and poppler locations on PATH."""
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([*(d for d in TOOL_DIRS if Path(d).is_dir()), env.get("PATH", "")])
    return env


def run_tool(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[bytes]:
    """Run a program of TeX or poppler to its end, or until TIME_LIMIT, and keep what it prints. The programs it
    started never outlive this call."""
    if _STOPPED.is_set():
        raise BuildError(STOPPED)
    pipe = subprocess.PIPE
    try:
        run = subprocess.Popen(cmd, cwd=cwd, env=env or tool_env(), stdout=pipe, stderr=pipe, start_new_session=True)
    except FileNotFoundError as exc:
        if exc.filename != cmd[0]:  # the folder to run it in is gone
            raise
        raise BuildError(f"{cmd[0]} was not found. The README of Stet lists the programs it needs.") from exc
    _RUNNING.add(run.pid)
    if _STOPPED.is_set():  # in the meantime
        _kill(run.pid)
    try:
        out, err = run.communicate(timeout=TIME_LIMIT)
    except BaseException as exc:
        _kill(run.pid)
        run.communicate()
        if isinstance(exc, subprocess.TimeoutExpired):
            raise BuildError(f"{cmd[0]} was stopped after {TIME_LIMIT // 60} minutes") from exc
        raise
    finally:
        _RUNNING.discard(run.pid)
    if _STOPPED.is_set():
        raise BuildError(STOPPED)
    if check and run.returncode:
        raise subprocess.CalledProcessError(run.returncode, cmd, out, err)
    return subprocess.CompletedProcess(cmd, run.returncode, out, err)


def _kill(group: int) -> None:
    """End a process group. A program that is just being started can miss the signal, so it is sent until none is left
    to take it."""
    with contextlib.suppress(ProcessLookupError, PermissionError):  # the second: only ended ones are left (macOS)
        for _ in range(KILL_TRIES):
            os.killpg(group, signal.SIGKILL)
            time.sleep(0.01)


def stop_tools() -> None:
    """End every program that runs, and start no other: the service is going down."""
    _STOPPED.set()
    for group in list(_RUNNING):
        _kill(group)


def printed(run: subprocess.CompletedProcess[bytes]) -> str:
    return run.stdout.decode("utf-8", "replace")


def inside(path: str) -> bool:
    """Whether a path relative to a folder stays in it."""
    return not posixpath.isabs(path) and posixpath.normpath(path).split("/")[0] != ".."
