// Made by scripts/make_contract.py from src/stet/shapes.py. Do not edit.

export type Actor = "user" | "agent";

export type IssueKind = "change" | "comment";

export type Decision = "ok" | "pick" | "fix" | "talk" | "hold";

export type Turn = "user" | "agent" | "hold" | "closed";

export type Role = "added" | "removed" | "note" | "skip" | "mixed";

export type RectKind = "added" | "removed" | "note" | "skip" | "mixed" | "quote" | "box";

export type ViewerName = "pages";

/** A rectangle on page `p`, in fractions of the page from its top left. */
export interface Rect {
  p: number;
  x: number;
  y: number;
  w: number;
  h: number;
}

/** What is marked on a page, and as what. */
export interface MarkRect {
  p: number;
  x: number;
  y: number;
  w: number;
  h: number;
  lo: number;
  hi: number;
  k: RectKind;
}

/** Where the number of an issue stands beside the text. */
export interface Badge {
  p: number;
  x: number;
  y: number;
}

/** A drawn box with what was printed in it, and the place in the source that was typeset there. */
export interface Box {
  page: number;
  x: number;
  y: number;
  w: number;
  h: number;
  text: string;
  file: string;
  line: number;
}

/** One answer the agent offers; `closes` if it leaves nothing to do. */
export interface Option {
  label: string;
  detail: string;
  recommended: boolean;
  closes: boolean;
}

/** A question of the agent to the author. */
export interface Ask {
  question: string;
  options: Option[];
}

/** One reply in the thread of an issue, or an event such as marks written out of the document. */
export interface Entry {
  seq: number;
  ts: string;
  actor: Actor;
  version: number;
  round: number;
  text?: string;
  decision?: Decision | null;
  rev?: string;
  pick?: Option;
  ask?: Ask;
  reopens?: boolean;
  event?: "kept-added" | "kept-removed";
}

/** A mark that no issue owns. */
export interface LooseMark {
  key: string;
  file: string;
  line: number;
  macro: string;
  label: string;
  role: Role;
  text: string;
  rects: MarkRect[];
  page: number;
}

/** An issue with the place the last build found for it, and the reply the author has begun. */
export interface Issue {
  decision: Decision | null;
  verdict: Entry | null;
  ask: Ask | null;
  turn: Turn;
  changed: boolean;
  rounds: number;
  n: number;
  kind: IssueKind;
  title: string;
  source: string;
  before: string;
  opened_by: Actor;
  box: Box | null;
  entries: Entry[];
  file: string;
  line: number;
  lines: [string, number, number][];
  rects: MarkRect[];
  badges: Badge[];
  page: number;
  after: string;
  rev: string;
  lost: boolean;
  draft: string;
}

/** The review page of a document that has not been typeset yet. */
export interface UnbuiltView {
  title: string;
  built: false;
  built_at: null;
  events: number;
  issues: Issue[];
  unassigned: LooseMark[];
  pages: string[];
}

/** The review page. `dpi` names the resolutions its pages can be had in, `photos` where they show photographs. */
export interface BuiltView {
  title: string;
  built: true;
  built_at: string;
  events: number;
  issues: Issue[];
  unassigned: LooseMark[];
  pages: string[];
  viewer: ViewerName;
  version: number;
  pdf_sha: string;
  page_w: number;
  page_h: number;
  photos: Rect[];
  dpi: number[];
}

export type View = UnbuiltView | BuiltView;

/** How the author's replies reach the agent, and how many wait for it. `live`: each goes at once; `unsent`: the author has not handed them over; `coming`: they were, and the agent has not fetched them; `working`: it has; `listening`: an agent is there for more. */
export interface Handover {
  live: boolean;
  unsent: number;
  coming: number;
  working: number;
  listening: boolean;
}

/** What the review page polls. */
export interface Meta {
  built_at: string | null;
  stale: boolean;
  events: number;
  handover: Handover;
}

/** A document on the home page; one that cannot be read has only `project` and `error`. */
export interface DocumentEntry {
  project: string;
  error?: string;
  title?: string;
  source?: string;
  user?: number;
  agent?: number;
  hold?: number;
  closed?: number;
  built_at?: string | null;
  version?: number;
  pdf_sha?: string;
  page_w?: number;
  page_h?: number;
  cover?: string;
}

/** The home page: the documents, when an agent last called, and the folder documents must be under, if any. */
export interface Overview {
  documents: DocumentEntry[];
  agent_seen: string | null;
  root: string;
}
