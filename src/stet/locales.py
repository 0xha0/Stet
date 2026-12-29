"""The languages of the pages. Each is a file of messages in web/locales; adding a file adds a language."""

from __future__ import annotations

import json
from importlib import resources

from . import config
from .errors import Refused

FALLBACK = "en"
MESSAGES = {
    path.name.removesuffix(".json"): json.loads(path.read_text(encoding="utf-8"))
    for path in sorted((resources.files("stet") / "web" / "locales").iterdir(), key=lambda path: path.name)
    if path.name.endswith(".json")
}


def chosen() -> str:
    """The language the author chose in a page, or "" as long as they have not."""
    code = config.settings().get("language", "")
    return code if code in MESSAGES else ""


def choose(code: str) -> str:
    if code not in MESSAGES:
        raise Refused(f"language must be one of {sorted(MESSAGES)}")
    config.change_settings(language=code)
    return code


def of_page(accept: str) -> str:
    """The language to show a page in: the chosen one, else the first the browser asks for that there is."""
    wanted = [tag.split(";")[0].strip().lower().split("-")[0] for tag in accept.split(",")]
    return chosen() or next((code for code in wanted if code in MESSAGES), FALLBACK)


def write_in() -> str:
    """The language the agent is to write in, in words."""
    code = chosen()
    return MESSAGES[code]["language.english"] if code else "the language the author writes in"
