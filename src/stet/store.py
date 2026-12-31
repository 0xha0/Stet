"""What a review project remembers: the conversation (an append-only event log, from which the issues are
derived) and the spans (which pieces of the document's text belong to which issue)."""

from __future__ import annotations

import json
from contextlib import AbstractContextManager
from datetime import datetime
from pathlib import Path
from typing import Any, get_args

from .errors import Refused
from .marks import Mark
from .project import Project
from .shapes import (
    Actor,
    Ask,
    Box,
    Decision,
    Entry,
    Event,
    IssueKind,
    Opened,
    Option,
    PostEvent,
    ResolvedEvent,
    Span,
    Standing,
    Thread,
    Turn,
)
from .util import hold, read_json, sha1, write_json

ACTORS = get_args(Actor)
DECISIONS = get_args(Decision)  # the author's verdict, an attribute of one reply
NEEDS_TEXT = ("fix", "talk")
KINDS = get_args(IssueKind)
LOST = "lost"  # stands in for the text hash of an issue whose text is no longer in the document


def text_rev(text: str) -> str:
    """Short hash of a text with its whitespace removed: what a verdict was given on."""
    return sha1("".join(text.split()))[:10]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def locked(project: Project) -> AbstractContextManager[None]:
    """Hold the project for one change; never for long, since every reply waits for it."""
    return hold(project.dir / ".lock")


def building(project: Project) -> AbstractContextManager[None]:
    """Hold the project's cache for one build. It is taken before `locked`, never inside it."""
    return hold(project.cache / "build.lock")


# ---- the conversation ----


def log_path(project: Project) -> Path:
    return project.dir / "events.jsonl"


def _read_log(path: Path) -> tuple[list[Event], int]:
    """The events of a log and the length of the part that holds them. A last line without an end was cut off while it
    was written, by a full disk or a crash: nobody was told that it was stored, so it does not count."""
    raw = path.read_bytes() if path.exists() else b""
    whole = raw[: raw.rfind(b"\n") + 1]
    events = []
    for number, line in enumerate(whole.split(b"\n"), 1):
        if line.strip():
            try:
                events.append(json.loads(line))
            except ValueError as exc:
                raise Refused(f"{path} is damaged: line {number} does not hold JSON") from exc
    return events, len(whole)


def read_events(project: Project) -> list[Event]:
    return _read_log(log_path(project))[0]


def latest(project: Project) -> int:
    """The number of the last event; 0 without any."""
    return len(read_events(project))


def append_event(project: Project, event: dict[str, Any]) -> dict[str, Any]:
    """Append one event; a new issue gets the next free number."""
    path = log_path(project)
    with locked(project):
        events, end = _read_log(path)
        if event["type"] == "open":
            event["issue"] = max((e["issue"] for e in events if e["type"] == "open"), default=0) + 1
        event = {"seq": len(events) + 1, "ts": now(), **event}
        with path.open("ab") as fh:
            fh.truncate(end)
            fh.write((json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
    return event


def open_issue(
    project: Project, actor: Actor, kind: str, title: str, *, source: str = "", before: str = "", box: Box | None = None
) -> int:
    """Start an issue. `before`: the text that stood there, for a change without markup. `box`: where the author
    drew it on a page."""
    if actor not in ACTORS or kind not in KINDS:
        raise Refused(f"an issue needs an actor from {ACTORS} and a kind from {KINDS}")
    event = {"type": "open", "actor": actor, "kind": kind, "title": title.strip(), "source": source, "before": before}
    return append_event(project, event | ({"box": box} if box else {}))["issue"]


def make_ask(ask: dict[str, Any]) -> Ask:
    """A question of the agent to the author, checked and with every field filled in; the recommended option leads."""
    given = ask.get("options")
    if not isinstance(given, list) or not all(isinstance(option, dict) for option in given):
        raise Refused('the options of ask are a list of {"label": ..., "detail": ...}')
    question = str(ask.get("question", "")).strip()
    options: list[Option] = [
        {
            "label": str(option.get("label", "")).strip(),
            "detail": str(option.get("detail", "")).strip(),
            "recommended": bool(option.get("recommended")),
            "closes": bool(option.get("closes")),
        }
        for option in given
    ]
    labels = {option["label"] for option in options}
    if not question or not 2 <= len(options) <= 4 or "" in labels or len(labels) < len(options):
        raise Refused("ask needs a question and 2 to 4 options, each with its own label")
    if len([option for option in options if option["recommended"]]) > 1:
        raise Refused("recommend one option at most")
    return {"question": question, "options": sorted(options, key=lambda option: not option["recommended"])}


def post(
    project: Project,
    issue: int,
    actor: Actor,
    text: str,
    *,
    decision: str | None = None,
    pick: str = "",
    ask: dict[str, Any] | None = None,
    version: int = 0,
    rev: str = "",
) -> dict[str, Any]:
    """Add one reply to an issue. Only the author gives a decision; `pick` is the label of the option chosen from
    the question (`ask`) the agent left open."""
    text = text.strip()
    if actor not in ACTORS:
        raise Refused(f"actor must be one of {ACTORS}")
    if decision is not None and (actor != "user" or decision not in DECISIONS):
        raise Refused(f"decision {decision!r}: only the author decides, with one of {DECISIONS}")
    if not text and (decision is None or decision in NEEDS_TEXT):
        raise Refused("this reply needs some text")
    if ask is not None and actor != "agent":
        raise Refused("only the agent asks the author to choose")
    question = find(project, issue)["ask"]
    event: dict[str, Any] = {"type": "post", "actor": actor, "issue": issue, "text": text, "decision": decision}
    if ask is not None:
        event["ask"] = make_ask(ask)
    if decision == "pick":
        options = question["options"] if question else []
        event["pick"] = next((option for option in options if option["label"] == pick), None)
        if event["pick"] is None:
            raise Refused(f"issue #{issue} has no open option {pick!r}")
    elif decision == "ok" and question:
        raise Refused(f"issue #{issue} waits for a choice between its options")
    return append_event(project, event | {"version": version, "rev": rev})


def retract(project: Project, issue: int) -> str:
    """Take back the author's latest reply, as long as nothing has followed it; returns its text."""
    with locked(project):
        entries = find(project, issue)["entries"]
        last = entries[-1] if entries else None
        if last is None or last["actor"] != "user" or "text" not in last:
            raise Refused(f"issue #{issue}: the latest entry is not a reply of the author")
        append_event(project, {"type": "retract", "actor": "user", "issue": issue, "reply": last["seq"]})
    return last["text"]


def issues(project: Project, revs: dict[int, str] | None = None) -> dict[int, Thread]:
    """Issues derived from the log. `revs`: each issue's current text hash, to spot text changed after a verdict."""
    out: dict[int, Opened] = {}
    for event in read_events(project):
        n = event["issue"]
        if event["type"] == "open":
            out[n] = {
                "n": n,
                "kind": event["kind"],
                "title": event["title"],
                "source": event["source"],
                "before": event["before"],
                "opened_by": event["actor"],
                "box": event.get("box"),
                "entries": [],
            }
        elif n not in out:
            continue
        elif event["type"] == "post":
            out[n]["entries"].append(_reply(event))
        elif event["type"] == "resolved":
            out[n]["before"] = event["before"]
            out[n]["entries"].append(_resolved(event))
        elif event["type"] == "retract":
            out[n]["entries"] = [entry for entry in out[n]["entries"] if entry["seq"] != event["reply"]]
        else:
            del out[n]
    revs = revs or {}
    return {n: {**issue, **_standing(issue["entries"], revs.get(n, ""))} for n, issue in out.items()}


def _reply(event: PostEvent) -> Entry:
    entry: Entry = {
        "seq": event["seq"],
        "ts": event["ts"],
        "actor": event["actor"],
        "version": event["version"],
        "round": 1,
        "text": event["text"],
        "decision": event["decision"],
        "rev": event["rev"],
    }
    if "pick" in event:
        entry["pick"] = event["pick"]
    if "ask" in event:
        entry["ask"] = event["ask"]
    return entry


def _resolved(event: ResolvedEvent) -> Entry:
    return {
        "seq": event["seq"],
        "ts": event["ts"],
        "actor": event["actor"],
        "version": event["version"],
        "round": 1,
        "event": "kept-added" if event["keep"] == "added" else "kept-removed",
    }


def find(project: Project, n: int) -> Thread:
    """One issue, which must exist."""
    found = issues(project).get(n)
    if found is None:
        raise Refused(f"no issue #{n}")
    return found


def accepts(verdict: Entry) -> bool:
    """Whether a verdict takes the text as it stands: a confirmation, or an option that leaves nothing to do."""
    return verdict["decision"] == "ok" or ("pick" in verdict and verdict["pick"]["closes"])


def _closed(verdict: Entry | None, last: Entry) -> bool:
    """Whether nothing is left to do: the author accepted the text as it is and either wrote nothing for the agent
    to act on, or the agent answered what they wrote without a new version to look at."""
    if not verdict or not accepts(verdict) or last.get("ask"):
        return False
    return not verdict["text"] or (last["actor"] == "agent" and last["version"] == verdict["version"])


def _standing(entries: list[Entry], rev: str) -> Standing:
    """Rounds, the author's last verdict, the question that is open, and whose move it is. An entry that opens a
    closed issue again is marked `reopens`."""
    last: Entry | None = None
    verdict: Entry | None = None
    ask: Ask | None = None
    rounds, closed = 1, False
    for entry in entries:
        if "event" not in entry:
            if last and last["actor"] == "user" and entry["actor"] == "agent":
                rounds += 1  # a round runs from the agent's hand-back to the author's verdict
            last = entry
            if entry["decision"]:
                verdict = entry
            if entry["decision"] != "hold":  # a parked question stays open
                ask = entry.get("ask")
            was_closed, closed = closed, _closed(verdict, last)
            entry["reopens"] = was_closed and not closed
        entry["round"] = rounds
    # a confirmed text that reads differently now is the author's to look at again
    changed = bool(closed and verdict and verdict["rev"] and rev and verdict["rev"] != rev)
    return {
        "decision": verdict["decision"] if verdict else None,
        "verdict": verdict,
        "ask": ask,
        "turn": _turn(last, closed and not changed, changed),
        "changed": changed,
        "rounds": rounds,
    }


def _turn(last: Entry | None, closed: bool, changed: bool) -> Turn:
    if closed:
        return "closed"
    if changed or last is None or last["actor"] == "agent":
        return "user"
    return "hold" if last["decision"] == "hold" else "agent"


# ---- the spans: text of the document that belongs to an issue ----
#
# A row of spans.json is {"issue", "file", "macro", "text"}. With a macro it is a mark: a call of that macro
# around that text. Every mark of the document has a row, in reading order, with the issue that owns it or
# none; that order is what lets a mark be found again among others with the same text. Without a macro the
# row is a quote: plain source text. "start" is its place in the text of the file that has the hash "of", from which
# later builds follow it; "line" is the line there. A quote whose text was deleted is "gone": it keeps the text, and
# stands in front of the words "at", as does one with empty text.


def read_spans(project: Project) -> list[Span]:
    return read_json(project.dir / "spans.json", [])


def write_spans(project: Project, spans: list[Span]) -> None:
    write_json(project.dir / "spans.json", spans)


def quotes(spans: list[Span]) -> list[Span]:
    return [row for row in spans if not row.get("macro")]


def without_quotes(spans: list[Span], issue: int) -> list[Span]:
    return [row for row in spans if row.get("macro") or row["issue"] != issue]


def save_spans(
    project: Project,
    marks: list[Mark],
    texts: dict[str, str],
    owner: dict[int, int],
    orphans: list[tuple[Span, int]],
    quotes: list[Span],
) -> None:
    """Store every mark with its current text and its issue, so the next scan finds it again. The rows of marks that
    are gone are kept, each behind the mark whose index comes with it, and so are the quotes, at the end."""
    rows: list[tuple[int, int, Span]] = []
    for m in marks:
        row: Span = {
            "issue": owner.get(m.index),
            "file": m.file,
            "macro": m.macro,
            "text": m.plain(texts[m.file]),
        }
        rows.append((m.index, 0, row))
    rows += [(behind, 1, row) for row, behind in orphans]
    write_spans(project, [row for _, _, row in sorted(rows, key=lambda item: item[:2])] + quotes)


# ---- unsent replies ----


def read_drafts(project: Project) -> dict[str, str]:
    return read_json(project.dir / "drafts.json", {})


def save_draft(project: Project, issue: int, text: str) -> None:
    with locked(project):
        drafts = read_drafts(project)
        if text.strip():
            drafts[str(issue)] = text
        else:
            drafts.pop(str(issue), None)
        write_json(project.dir / "drafts.json", drafts)
