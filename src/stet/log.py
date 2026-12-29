"""The log of the service: what it did, and the stack of every fault. It never holds text of a document."""

from __future__ import annotations

import logging
import subprocess
import sys
import traceback

# Their messages name a file, a program, a field or a type. Any other message may quote the document.
NAMING = (OSError, subprocess.SubprocessError, LookupError, TypeError, AttributeError, ImportError)


class Discreet(logging.Formatter):
    """Writes the whole stack of an exception, and its message only if that cannot hold text of a document."""

    def format(self, record: logging.LogRecord) -> str:
        record.exc_text = None  # another handler may have left the whole text of the exception here
        return super().format(record)

    def formatException(self, ei) -> str:
        parts, exc = [], ei[1]
        while exc:
            what = f"{type(exc).__name__}: {exc}" if isinstance(exc, NAMING) else type(exc).__name__
            parts.append("".join([*traceback.format_tb(exc.__traceback__), what]))
            exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
        return "\n\nwhich came from\n\n".join(parts)


def start() -> None:
    """Send the log of the service, and the warnings of its libraries, to the standard error output."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(Discreet("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)
    logging.getLogger("stet").setLevel(logging.INFO)
