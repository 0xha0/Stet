"""The shapes of the values that Stet stores as JSON and answers with. scripts/make_contract.py makes
frontend/src/shared/shapes.ts from this file, so the pages use the same names and fields."""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict

Actor = Literal["user", "agent"]
IssueKind = Literal["change", "comment"]
Decision = Literal["ok", "pick", "fix", "talk", "hold"]
Turn = Literal["user", "agent", "hold", "closed"]
Role = Literal["added", "removed", "note", "skip", "mixed"]
RectKind = Literal["added", "removed", "note", "skip", "mixed", "quote", "box"]
Side = Literal["added", "removed"]
ViewerName = Literal["pages"]

# ---- places on the pages ----


class Rect(TypedDict):
    """A rectangle on page `p`, in fractions of the page from its top left."""

    p: int
    x: float
    y: float
    w: float
    h: float


class SpanRect(Rect):
    """A part of a line, with the left and right edge of the column of text it lies in."""

    lo: float
    hi: float


class MarkRect(SpanRect):
    """What is marked on a page, and as what."""

    k: RectKind


class Badge(TypedDict):
    """Where the number of an issue stands beside the text."""

    p: int
    x: float
    y: float


class DrawnBox(TypedDict):
    """A box as the author drew it on a page."""

    page: int
    x: float
    y: float
    w: float
    h: float


class Box(DrawnBox):
    """A drawn box with what was printed in it, and the place in the source that was typeset there."""

    text: str
    file: str
    line: int


# ---- the conversation ----


class Option(TypedDict):
    """One answer the agent offers; `closes` if it leaves nothing to do."""

    label: str
    detail: str
    recommended: bool
    closes: bool


class Ask(TypedDict):
    """A question of the agent to the author."""

    question: str
    options: list[Option]


class OpenEvent(TypedDict):
    type: Literal["open"]
    seq: int
    ts: str
    issue: int
    actor: Actor
    kind: IssueKind
    title: str
    source: str
    before: str
    box: NotRequired[Box]


class PostEvent(TypedDict):
    type: Literal["post"]
    seq: int
    ts: str
    issue: int
    actor: Actor
    text: str
    decision: Decision | None
    version: int
    rev: str
    pick: NotRequired[Option]
    ask: NotRequired[Ask]


class ResolvedEvent(TypedDict):
    """The marks of an issue were written out of the document."""

    type: Literal["resolved"]
    seq: int
    ts: str
    issue: int
    actor: Actor
    keep: Side
    before: str
    version: int


class RetractEvent(TypedDict):
    type: Literal["retract"]
    seq: int
    ts: str
    issue: int
    actor: Actor
    reply: int


class WithdrawEvent(TypedDict):
    type: Literal["withdraw"]
    seq: int
    ts: str
    issue: int
    actor: Actor


Event = OpenEvent | PostEvent | ResolvedEvent | RetractEvent | WithdrawEvent


class Entry(TypedDict):
    """One reply in the thread of an issue, or an event such as marks written out of the document."""

    seq: int
    ts: str
    actor: Actor
    version: int
    round: int
    text: NotRequired[str]
    decision: NotRequired[Decision | None]
    rev: NotRequired[str]
    pick: NotRequired[Option]
    ask: NotRequired[Ask]
    reopens: NotRequired[bool]
    event: NotRequired[Literal["kept-added", "kept-removed"]]


class Standing(TypedDict):
    """How far the conversation about an issue is."""

    decision: Decision | None
    verdict: Entry | None
    ask: Ask | None
    turn: Turn
    changed: bool
    rounds: int


class Opened(TypedDict):
    """An issue as it was opened, and what was said and done since."""

    n: int
    kind: IssueKind
    title: str
    source: str
    before: str
    opened_by: Actor
    box: Box | None
    entries: list[Entry]


class Thread(Standing, Opened):
    """An issue as the log tells it."""


# ---- the document ----


class Span(TypedDict):
    """A row of spans.json: see `store`."""

    issue: int | None
    file: str
    macro: str | None
    text: str
    line: NotRequired[int]
    start: NotRequired[int]
    of: NotRequired[str]
    at: NotRequired[str]
    gone: NotRequired[bool]


class Version(TypedDict):
    version: int
    ts: str
    sha: str
    files: dict[str, str]


class Placement(TypedDict):
    """Where an issue stands, in the sources and on the pages, and how its text reads."""

    file: str
    line: int
    lines: list[tuple[str, int, int]]
    rects: list[MarkRect]
    badges: list[Badge]
    page: int
    before: str
    after: str
    rev: str
    lost: bool


class LooseMark(TypedDict):
    """A mark that no issue owns."""

    key: str
    file: str
    line: int
    macro: str
    label: str
    role: Role
    text: str
    rects: list[MarkRect]
    page: int


class Guess(TypedDict):
    """A mark that was given to an issue by its place alone."""

    issue: int
    key: str
    text: str


class Quoted(TypedDict):
    """Source text that stands in its file exactly once, as the agent names a place."""

    file: str
    quote: str


class Passage(TypedDict):
    """A piece of a source file, from a line on."""

    file: str
    line: int
    text: str


class Rendering(TypedDict):
    """The page images of one PDF, and the size of its pages in points."""

    pdf_sha: str
    pages: list[str]
    page_w: float
    page_h: float


class BuildData(Rendering):
    """cache/data.json: everything one build found out."""

    layout: int
    built_at: str
    version: int
    source_sha: str
    issues: dict[str, Placement]
    unassigned: list[LooseMark]
    orphans: list[Span]
    guessed: list[Guess]
    unplaced: list[int]
    elsewhere: NotRequired[list[Passage]]  # missing in what an earlier Stet built
    photos: list[Rect]


# ---- what the pages are answered ----


class Issue(Thread, Placement):
    """An issue with the place the last build found for it, and the reply the author has begun."""

    draft: str


class UnbuiltView(TypedDict):
    """The review page of a document that has not been typeset yet."""

    title: str
    built: Literal[False]
    built_at: None
    events: int
    issues: list[Issue]
    unassigned: list[LooseMark]
    pages: list[str]


class BuiltView(TypedDict):
    """The review page. `dpi` names the resolutions its pages can be had in, `photos` where they show photographs."""

    title: str
    built: Literal[True]
    built_at: str
    events: int
    issues: list[Issue]
    unassigned: list[LooseMark]
    pages: list[str]
    viewer: ViewerName
    version: int
    pdf_sha: str
    page_w: float
    page_h: float
    photos: list[Rect]
    dpi: list[int]


View = UnbuiltView | BuiltView


class Handover(TypedDict):
    """How the author's replies reach the agent, and how many wait for it. `live`: each goes at once; `unsent`: the
    author has not handed them over; `coming`: they were, and the agent has not fetched them; `working`: it has;
    `listening`: an agent is there for more."""

    live: bool
    unsent: int
    coming: int
    working: int
    listening: bool


class Progress(TypedDict):
    """When the document was typeset, whether its sources moved on, how long the log is."""

    built_at: str | None
    stale: bool
    events: int


class Meta(Progress):
    """What the review page polls."""

    handover: Handover


class DocumentEntry(TypedDict):
    """A document on the home page; one that cannot be read has only `project` and `error`."""

    project: str
    error: NotRequired[str]
    title: NotRequired[str]
    source: NotRequired[str]
    user: NotRequired[int]
    agent: NotRequired[int]
    hold: NotRequired[int]
    closed: NotRequired[int]
    built_at: NotRequired[str | None]
    version: NotRequired[int]
    pdf_sha: NotRequired[str]
    page_w: NotRequired[float]
    page_h: NotRequired[float]
    cover: NotRequired[str]


class Overview(TypedDict):
    """The home page: the documents, when an agent last called, and the folder documents must be under, if any."""

    documents: list[DocumentEntry]
    agent_seen: str | None
    root: str
