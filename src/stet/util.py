"""Small file and process helpers shared by the modules."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import threading
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path, PurePath
from typing import Any

from .errors import BuildError, Refused
from .system import TOOL_DIRS, Program, locked, patiently

TIME_LIMIT = 600  # seconds one run of a program may take
STOPPED = "Stet was stopped while it typeset the document"
_RUNNING: set[Program] = set()  # the programs that run now
_STOPPED = threading.Event()  # set when the service goes down
_THREADS: dict[str, threading.RLock] = {}
_HELD: dict[str, int] = {}


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(patiently(lambda: path.read_text(encoding="utf-8")))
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
        patiently(lambda: new.replace(path))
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
        with path.open("a") as fh, locked(fh):
            _HELD[key] = 1
            try:
                yield
            finally:
                _HELD[key] = 0


def sha1(data: str | bytes) -> str:
    return hashlib.sha1(data.encode() if isinstance(data, str) else data).hexdigest()


def tool_env() -> dict[str, str]:
    """The environment with the usual TeX and poppler locations on PATH. On Windows a program is also looked for in
    the folder it is called from, where a document could bring one along; the variable turns that off."""
    env = os.environ | {"NoDefaultCurrentDirectoryInExePath": "1"}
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
    try:
        program = Program(cmd, cwd, env or tool_env())
    except FileNotFoundError as exc:
        if exc.filename not in (cmd[0], None):  # the folder to run it in is gone; Windows names no program
            raise
        raise BuildError(f"{cmd[0]} was not found. The README of Stet lists the programs it needs.") from exc
    run = program.run
    _RUNNING.add(program)
    if _STOPPED.is_set():  # in the meantime
        program.kill()
    try:
        out, err = run.communicate(timeout=TIME_LIMIT)
    except BaseException as exc:
        program.kill()
        run.communicate()
        if isinstance(exc, subprocess.TimeoutExpired):
            raise BuildError(f"{cmd[0]} was stopped after {TIME_LIMIT // 60} minutes") from exc
        raise
    finally:
        _RUNNING.discard(program)
    if _STOPPED.is_set():
        raise BuildError(STOPPED)
    if check and run.returncode:
        raise subprocess.CalledProcessError(run.returncode, cmd, out, err)
    return subprocess.CompletedProcess(cmd, run.returncode, out, err)


def stopping() -> bool:
    """Whether the service is going down."""
    return _STOPPED.is_set()


def stop_tools() -> None:
    """End every program that runs, and start no other: the service is going down."""
    _STOPPED.set()
    for program in list(_RUNNING):
        program.kill()


def printed(run: subprocess.CompletedProcess[bytes]) -> str:
    """What a program wrote, in lines that end as in Python; on Windows they end in \\r\\n."""
    return run.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def inside(path: str) -> bool:
    """Whether a path relative to a folder stays in it. On Windows one that names a drive does not."""
    place = PurePath(os.path.normpath(path))
    return not place.anchor and place.parts[:1] != ("..",)


def path_in(folder: Path, path: str | Path) -> str | None:
    """A file's path relative to a folder, written with `/` as in a document; None if it is not in there."""
    try:
        rel = os.path.relpath(path, folder)
    except ValueError:  # on another drive of Windows
        return None
    return Path(rel).as_posix() if inside(rel) else None
