"""When the agent hears of the author's replies: at once while the review is live, otherwise when the author hands them
over. An agent waits with a request that is answered once there is something to do."""

from __future__ import annotations

import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, TypedDict

import anyio

from . import store
from .project import Project
from .shapes import Handover
from .util import read_json, stopping, write_json

HELD = 240  # seconds until a request that waits is answered with "again": no connection stays silent for long
LOOK = 0.4  # seconds between two looks at the files, which a command can have changed too
BACK = 15  # seconds an agent has to ask again before the page says that none waits
WAKES = 60  # seconds an agent has to read its inbox after it was told that there is something to do
Outcome = Literal["due", "replaced", "again", "gone"]


class Kept(TypedDict):
    """handover.json. `sent`: the last event that was handed over, 0 once the agent has fetched it; `read`: the last
    event the agent knows of."""

    live: bool
    sent: int
    read: int


def _file(project: Project) -> Path:
    return project.dir / "handover.json"


def _kept(project: Project) -> Kept:
    return {"live": False, "sent": 0, "read": 0, **read_json(_file(project), {})}


def _change(project: Project, **changes: Any) -> None:
    with store.locked(project):
        write_json(_file(project), {**_kept(project), **changes})


def go_live(project: Project, live: bool) -> None:
    _change(project, live=live)


def send(project: Project) -> None:
    """The author hands over every reply that waits for the agent, also those it has read and not answered."""
    _change(project, sent=store.latest(project))


def take(project: Project, known: int) -> None:
    """The agent has read its inbox and knows of every event up to this one."""
    with store.locked(project):
        sent = _kept(project)["sent"]
        _change(project, sent=sent if sent > known else 0, read=known)
    agents.fetched(project)


def state(project: Project) -> Handover:
    """Where the replies are that wait for the agent, and whether one is there for them."""
    kept = _kept(project)
    replies = [issue["entries"][-1]["seq"] for issue in store.issues(project).values() if issue["turn"] == "agent"]
    coming = [seq for seq in replies if seq <= kept["sent"] or (kept["live"] and seq > kept["read"])]
    working = [seq for seq in replies if kept["sent"] < seq <= kept["read"]]
    return {
        "live": kept["live"],
        "unsent": len(replies) - len(coming) - len(working),
        "coming": len(coming),
        "working": len(working),
        "listening": agents.listening(project),
    }


def due(project: Project) -> bool:
    """Whether the agent has something to do that it does not know of."""
    return state(project)["coming"] > 0


@dataclass(eq=False)
class Agent:
    """One that waits for replies, or did just now."""

    until: float = math.inf  # it is given up then
    woken: bool = False


class Waiting:
    """The agents that wait, one for each project: the last to come takes the place of the one before, so that no two
    edit the same document."""

    def __init__(self) -> None:
        self.agents: dict[Path, Agent] = {}

    def listening(self, project: Project) -> bool:
        """Whether an agent is there for replies; one that was woken counts until it has fetched them."""
        agent = self.agents.get(project.dir)
        return agent is not None and time.monotonic() < agent.until

    def fetched(self, project: Project) -> None:
        agent = self.agents.get(project.dir)
        if agent and agent.woken:
            del self.agents[project.dir]

    async def wait(self, project: Project, gone: Callable[[], Awaitable[bool]]) -> Outcome:
        """Until there is something to do. `gone`: whether the agent has hung up."""
        me = self.agents[project.dir] = Agent()
        outcome: Outcome = "gone"
        try:
            outcome = await self._outcome(project, me, gone)
            return outcome
        finally:
            stays = {"due": WAKES, "again": BACK}.get(outcome, 0)
            me.until, me.woken = time.monotonic() + stays, outcome == "due"

    async def _outcome(self, project: Project, me: Agent, gone: Callable[[], Awaitable[bool]]) -> Outcome:
        until, seen = time.monotonic() + HELD, None
        while time.monotonic() < until and not stopping():
            if await gone():
                return "gone"
            if self.agents.get(project.dir) is not me:
                return "replaced"
            now = _stamps(project)
            if now != seen and await anyio.to_thread.run_sync(due, project):
                return "due"
            seen = now
            await anyio.sleep(LOOK)
        return "again"


def _stamps(project: Project) -> list[tuple[int, int]]:
    """What changes with every reply and with every choice of the author."""
    files = [path.stat() for path in (store.log_path(project), _file(project)) if path.exists()]
    return [(file.st_mtime_ns, file.st_size) for file in files]


agents = Waiting()
