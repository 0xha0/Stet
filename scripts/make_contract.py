"""Write what the pages and the service agree on, so that a change on one side shows on the other:

- frontend/src/shared/shapes.ts: the TypeScript form of the answers described in src/stet/shapes.py
- frontend/src/review/contract.json: requests of the review page, and what an issue looks like after each

Run it after a change of either: uv run python scripts/make_contract.py
tests/test_contract.py fails while the files are out of date."""

from __future__ import annotations

import inspect
import json
import os
import tempfile
import types
from pathlib import Path
from typing import Any, Literal, NotRequired, Union, get_args, get_origin, get_type_hints, is_typeddict
from unittest.mock import patch

from starlette.testclient import TestClient

from stet import build, config, server, service, shapes, store
from stet.util import write_json

SRC = Path(__file__).parents[1] / "frontend" / "src"
SHAPES, CONTRACT = SRC / "shared" / "shapes.ts", SRC / "review" / "contract.json"
ANSWERS = ("View", "Meta", "Overview")  # the shapes the pages receive; the rest follows from them

# ---- the types ----

NAMES = {name: value for name, value in vars(shapes).items() if get_origin(value) in (Literal, types.UnionType, Union)}
BASIC = {str: "string", int: "number", float: "number", bool: "boolean", type(None): "null"}


def _typescript(hint: Any, known: dict[str, Any]) -> str:
    """A type as TypeScript writes it; the named types it uses are added to `known`."""
    if hint in BASIC:
        return BASIC[hint]
    if is_typeddict(hint):
        known[hint.__name__] = hint
        return hint.__name__
    name = next((name for name, value in NAMES.items() if value == hint), None)
    if name:
        known[name] = hint
        return name
    return _written_out(hint, known)


def _written_out(hint: Any, known: dict[str, Any]) -> str:
    origin, args = get_origin(hint), get_args(hint)
    if origin is Literal:
        return " | ".join(json.dumps(value) for value in args)
    if origin in (types.UnionType, Union):
        return " | ".join(_typescript(arg, known) for arg in args)
    if origin is list:
        inner = _typescript(args[0], known)
        return f"({inner})[]" if " | " in inner else f"{inner}[]"
    if origin is tuple:
        return f"[{', '.join(_typescript(arg, known) for arg in args)}]"
    raise TypeError(f"no TypeScript form for {hint}")


def _declaration(name: str, hint: Any, known: dict[str, Any]) -> str:
    if not is_typeddict(hint):
        return f"export type {name} = {_written_out(hint, known)};\n"
    lines = [f"/** {' '.join(inspect.cleandoc(hint.__doc__).split())} */"] if hint.__doc__ else []
    lines.append(f"export interface {name} {{")
    for field, value in get_type_hints(hint, include_extras=True).items():
        optional = get_origin(value) is NotRequired
        lines.append(
            f"  {field}{'?' if optional else ''}: {_typescript(get_args(value)[0] if optional else value, known)};"
        )
    return "\n".join([*lines, "}\n"])


def typescript() -> str:
    known: dict[str, Any] = {name: getattr(shapes, name) for name in ANSWERS}
    written: dict[str, str] = {}
    while missing := [name for name in known if name not in written]:
        for name in missing:
            written[name] = _declaration(name, known[name], known)
    in_order = [written[name] for name in vars(shapes) if name in written]
    return "\n".join(["// Made by scripts/make_contract.py from src/stet/shapes.py. Do not edit.\n", *in_order])


# ---- the conversation ----

ASK = {"question": "Keep it?", "options": [{"label": "Delete"}, {"label": "Keep", "closes": True}]}
QUESTION: dict[str, Any] = {"text": "Which one?", "ask": ASK}
STATEMENT: dict[str, Any] = {"text": "I changed it."}


def _post(text: str, **verdict: str) -> dict[str, Any]:
    """The call of the page's `post`, and the request it sends."""
    seen = {"version": 1, "rev": ""}
    return {"call": ["post", 1, text, verdict, seen], "path": "post", "body": {"n": 1, "text": text, **verdict, **seen}}


def _on_issue(name: str) -> dict[str, Any]:
    return {"call": [name, 1], "path": name, "body": {"n": 1}}


DRAFT = {"call": ["draft", 1, "Half a sen"], "path": "draft", "body": {"n": 1, "text": "Half a sen"}}
CASES: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {
    "a confirmation": (STATEMENT, [_post("", decision="ok")]),
    "a confirmation with a remark": (STATEMENT, [_post("Fine, but look at line 3.", decision="ok")]),
    "a change asked for": (STATEMENT, [_post("Shorter.", decision="fix")]),
    "a question of the author": (STATEMENT, [_post("Why?", decision="talk")]),
    "an issue put on hold": (STATEMENT, [_post("", decision="hold")]),
    "a question put on hold": (QUESTION, [_post("", decision="hold")]),
    "an option with work to do": (QUESTION, [_post("", decision="pick", pick="Delete")]),
    "an option that closes": (QUESTION, [_post("", decision="pick", pick="Keep")]),
    "an unsent reply": (STATEMENT, [DRAFT]),
    "a reply sent after it was kept": (STATEMENT, [DRAFT, _post("Half a sentence.", decision="fix")]),
    "a reply taken back": (QUESTION, [_post("Shorter.", decision="fix"), _on_issue("retract")]),
    "a confirmation taken back": (STATEMENT, [_post("", decision="ok"), _on_issue("retract")]),
}
TOLD = ("kind", "opened_by", "decision", "verdict", "ask", "turn", "changed", "rounds", "entries", "draft")


def _told(client: TestClient, base: str) -> dict[str, Any]:
    """What the review page is told of the conversation, without the times."""
    issue = client.get(f"{base}/view").json()["issues"][0]
    told = {key: issue[key] for key in TOLD}
    for entry in [*told["entries"], *([told["verdict"]] if told["verdict"] else [])]:
        entry["ts"] = ""
    return told


def _play(folder: Path, first: dict[str, Any], requests: list[dict[str, Any]]) -> dict[str, Any]:
    source = folder / "doc"
    source.mkdir(parents=True)
    (source / "main.tex").write_text("text\n", encoding="utf-8")
    slug = config.create_project(str(source), "main.tex", "T", "", [])
    project = config.resolve_project(slug)
    service.open_issue(project, "agent", "Title", **first)
    nothing = {"pages": [], "photos": [], "issues": {}, "unassigned": [], "orphans": [], "guessed": [], "unplaced": []}
    sizes = {"pdf_sha": "0", "page_w": 612, "page_h": 792}
    made = {"layout": build.LAYOUT, "built_at": store.now(), "version": 1, "source_sha": ""}
    write_json(project.cache / "data.json", made | sizes | nothing)
    base = f"/p/{slug}"
    with TestClient(server.app(), base_url="http://127.0.0.1:6281") as client:
        before = _told(client, base)
        for request in requests:
            answer = client.post(f"{base}/{request['path']}", json=request["body"])
            assert answer.is_success, answer.text
        return {"before": before, "requests": requests, "after": _told(client, base)}


def contract() -> str:
    """Every case played against the real service, in a home folder of its own."""
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"STET_HOME": f"{folder}/home"}):
        played = {name: _play(Path(folder) / str(i), *case) for i, (name, case) in enumerate(CASES.items())}
    lines = [f" {json.dumps(name)}: {json.dumps(case, ensure_ascii=False)}" for name, case in played.items()]
    return "{\n" + ",\n".join(lines) + "\n}\n"


if __name__ == "__main__":
    SHAPES.write_text(typescript(), encoding="utf-8")
    CONTRACT.write_text(contract(), encoding="utf-8")
