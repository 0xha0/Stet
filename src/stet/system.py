"""What Windows does its own way: where programs are, locking and replacing files, telling a link, and ending a program
together with everything it started."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, TypeVar

T = TypeVar("T")
PATIENCE = 3.0  # seconds to wait on Windows for a file that somebody has open
KILL_TRIES = 20

if sys.platform == "win32":
    import ctypes
    import msvcrt
    import stat

    import pywintypes
    import win32api
    import win32con
    import win32file
    import win32job
    import win32process

    LINKS = (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT)  # OneDrive marks its files with other tags

    TOOL_DIRS: tuple[str, ...] = ()  # the installers of TeX Live and poppler put them on PATH

    @contextmanager
    def locked(file: IO) -> Generator[None]:
        """Wait until no other process holds the file, then hold it."""
        handle = msvcrt.get_osfhandle(file.fileno())
        win32file.LockFileEx(handle, win32con.LOCKFILE_EXCLUSIVE_LOCK, 1, 0, pywintypes.OVERLAPPED())
        try:
            yield
        finally:
            win32file.UnlockFileEx(handle, 1, 0, pywintypes.OVERLAPPED())

    def patiently(action: Callable[[], T]) -> T:
        """Do something to a file that a reader, a virus scanner or a program that just ended may still have open:
        Windows refuses it until they are done."""
        end = time.monotonic() + PATIENCE
        while True:
            try:
                return action()
            except PermissionError:
                if time.monotonic() > end:
                    raise
                time.sleep(0.02)

    def is_link(path: Path) -> bool:
        return os.lstat(path).st_reparse_tag in LINKS

    class Program:
        """A program that runs in a job of its own, which holds all it starts and ends them with it."""

        def __init__(self, cmd: list[str], cwd: Path | None, env: dict[str, str]) -> None:
            self.job = win32job.CreateJobObject(None, "")
            limits = win32job.QueryInformationJobObject(self.job, win32job.JobObjectExtendedLimitInformation)
            limits["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(self.job, win32job.JobObjectExtendedLimitInformation, limits)
            # It waits until it is in the job, so that nothing it starts can be outside.
            flags, pipe = win32process.CREATE_SUSPENDED | win32process.CREATE_NO_WINDOW, subprocess.PIPE
            self.run = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=pipe, stderr=pipe, creationflags=flags)
            try:
                handle = win32api.OpenProcess(win32con.PROCESS_ALL_ACCESS, False, self.run.pid)
                win32job.AssignProcessToJobObject(self.job, handle)
                ctypes.WinDLL("ntdll").NtResumeProcess(ctypes.c_void_p(int(handle)))
            except BaseException:
                self.run.kill()
                raise

        def kill(self) -> None:
            win32job.TerminateJobObject(self.job, 1)

else:
    import fcntl
    import signal

    TOOL_DIRS = ("/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin")

    @contextmanager
    def locked(file: IO) -> Generator[None]:
        """Wait until no other process holds the file, then hold it."""
        fcntl.flock(file, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)

    def patiently(action: Callable[[], T]) -> T:
        """Do something to a file that others may have open."""
        return action()

    def is_link(path: Path) -> bool:
        return path.is_symlink()

    class Program:
        """A program that runs in a process group of its own, which holds all it starts."""

        def __init__(self, cmd: list[str], cwd: Path | None, env: dict[str, str]) -> None:
            pipe = subprocess.PIPE
            self.run = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=pipe, stderr=pipe, start_new_session=True)

        def kill(self) -> None:
            """End the group. A program that is just being started can miss the signal, so it is sent until none is
            left to take it."""
            with contextlib.suppress(ProcessLookupError, PermissionError):  # the second: only ended ones left (macOS)
                for _ in range(KILL_TRIES):
                    os.killpg(self.run.pid, signal.SIGKILL)
                    time.sleep(0.01)
