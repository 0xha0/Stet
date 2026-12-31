// What the review page works out from the data, without a DOM.
import type { Message } from "../../shared/i18n";
import { merged } from "../../shared/same";
import {
  type Decision,
  type Entry,
  type Handover,
  type Issue,
  TURNS,
  type Turn,
  type Verdict,
  type View,
} from "../../shared/types";

export type Filter = Turn | "all";
export const FILTERS: Filter[] = [...TURNS, "all"];

/** The verdicts that have a button of their own; an option of a question is picked. */
export type Given = Exclude<Decision, "pick">;

/** The author's verdicts, their shortcuts, and whether they must say something. The messages verdict.<key>, .effect
 * and .done name the button, its tooltip and what is reported once it is sent. */
export const DECISIONS = [
  { key: "fix", shortcut: "x", needsText: true },
  { key: "talk", shortcut: "d", needsText: true },
  { key: "ok", shortcut: "y", needsText: false },
  { key: "hold", shortcut: "h", needsText: false },
] as const satisfies { key: Given; shortcut: string; needsText: boolean }[];

export const visible = (issue: Pick<Issue, "turn">, filter: Filter) => filter === "all" || issue.turn === filter;
/** A box drawn on a page with nothing written yet. */
export const unsent = (issue: Issue) => !issue.entries.length && issue.opened_by === "user";
/** A reply the assistant wrote, not an event it left. */
export const answers = (entry: Entry) => entry.actor === "agent" && !entry.event;
/** The latest of those by its number, which grows over the whole document; 0 without any. */
export const answered = (issue: Issue) => issue.entries.findLast(answers)?.seq ?? 0;

/** Whether an issue shows its reply box: one that waits for the assistant or is closed does once the author wants to
 * write. */
export const takesReply = (issue: Issue, writing: boolean) =>
  issue.turn === "user" || issue.turn === "hold" || writing || Boolean(issue.draft);

/** What the author can send now, with `lead`, the verdict that stands out. An open question is not answered by
 * confirming, and there is nothing to confirm on a box just drawn; a change or a question can be sent once it is
 * written. */
export function sendable(issue: Issue, writing: boolean): { picks: string[]; verdicts: Given[]; lead: Given | null } {
  if (!takesReply(issue, writing)) return { picks: [], verdicts: [], lead: null };
  const closed = issue.turn === "closed";
  const written = Boolean(issue.draft.trim());
  const lead = written ? "fix" : "ok";
  const allowed: Record<Given, boolean> = {
    fix: written,
    talk: written,
    ok: !closed && !issue.ask && !unsent(issue),
    hold: !closed && issue.turn !== "hold",
  };
  return {
    picks: issue.ask?.options.map(({ label }) => label) ?? [],
    verdicts: DECISIONS.map(({ key }) => key).filter((key) => allowed[key]),
    lead: allowed[lead] ? lead : null,
  };
}

/** What the reply box of the open issue has to know. */
export interface ReplyState {
  /** the author opened the box, or the cursor is in it */
  writing: boolean;
  /** whether the service has the draft; null while there is nothing to say about it */
  saved: boolean | null;
  offline: boolean;
  /** a reply is on its way or is being taken back: the box takes no input */
  busy: boolean;
  /** the reply that is on its way, and why the last one was not taken */
  sending: Verdict | null;
  refused: string;
}

/** Something that was just done to an issue. It keeps its words while it fades. */
export interface Notice {
  n: number;
  what: Message;
  undoable: boolean;
  shown: boolean;
}

/** What the author chose to see. `query`: null while the search is closed; `last`: the issue opened last. */
export interface Choice {
  filter: Filter;
  query: string | null;
  focus: number | null;
  last: number | null;
  /** the latest reply the author has had before them, for each issue and, as `all`, when the page was opened */
  read: Read;
}
export type Read = { all: number; [n: number]: number };

/** What there is to see then. */
export interface Browsed {
  /** how many issues of each status the search finds */
  counts: Record<Filter, number>;
  /** the closed issues with a reply that came while the page was open, and the statuses that have any */
  news: Set<number>;
  newsIn: Set<Filter>;
  /** what the filter and the search find, and the place of the open issue in it, or -1 */
  found: Issue[];
  at: number;
  /** what the list shows: what was found, and the open issue for as long as it is open */
  listed: Issue[];
  /** the issues before and after the open one; with none open, seen from the one that was open last */
  before: Issue | null;
  after: Issue | null;
}

export function browse(issues: Issue[], { filter, query, focus, last, read }: Choice): Browsed {
  const matching = issues.filter((issue) => matches(issue, query));
  const counts = { all: matching.length, user: 0, agent: 0, hold: 0, closed: 0 };
  for (const { turn } of matching) counts[turn]++;
  const fresh = issues.filter((issue) => issue.n !== focus && answered(issue) > (read[issue.n] ?? read.all));
  const found = matching.filter((issue) => visible(issue, filter));
  const here = new Set(found);
  const shown = (issue: Issue) => here.has(issue) || issue.n === focus;
  const listed = issues.filter(shown);
  const from = issues.findIndex(({ n }) => n === (focus ?? last));
  // with none open there is always somewhere to go
  const [first, final] = focus === null ? [listed[0], listed.at(-1)] : [];
  return {
    counts,
    news: new Set(fresh.map(({ n }) => n)),
    newsIn: new Set(FILTERS.filter((key) => fresh.some((issue) => visible(issue, key)))),
    found,
    listed,
    at: found.findIndex(({ n }) => n === focus),
    before: issues.slice(0, Math.max(from, 0)).findLast(shown) ?? first ?? null,
    after: issues.slice(from + 1).find(shown) ?? final ?? null,
  };
}

/** The issue to go on with once one has left the list: the next, or the one before. */
export function following(listed: Issue[], n: number): Issue | undefined {
  const at = listed.findIndex((issue) => issue.n === n);
  return listed[at + 1] ?? listed[at - 1];
}

/** Whether an issue has every word of a query in its number, its title, its text or its replies. */
export function matches(issue: Issue, query: string | null): boolean {
  const words = (query ?? "").toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const said = issue.entries.flatMap(({ text, pick, ask }) => [
    text,
    pick?.label,
    ask?.question,
    ...(ask?.options.map(({ label }) => label) ?? []),
  ]);
  const all = [`#${issue.n}`, issue.title, issue.source, issue.file, issue.before, issue.after, issue.draft, ...said]
    .join("\n")
    .toLowerCase();
  return words.every((word) => all.includes(word));
}

/** What there is to say about the replies that wait for the assistant:
 * - unsent: the author has not handed them over;
 * - sent: they are on their way, `busy`: to an assistant that works on others, `away`: and none is there;
 * - working: the assistant has them, `left`: but waits for new ones without having answered;
 * - listening, none: there are none, and an assistant is there or not. */
type Stage = "unsent" | "sent" | "busy" | "away" | "working" | "left" | "listening" | "none";

export interface Handing {
  live: boolean;
  stage: Stage;
  /** how many replies are at that stage */
  n: number;
  /** the assistant comes for the replies by itself: it needs no message */
  comes: boolean;
  /** nothing waits for the author */
  reviewed: boolean;
}

export function handing(handover: Handover, issues: Issue[]): Handing {
  const { live, unsent, coming, working, listening } = handover;
  const comes = listening || working > 0;
  const reviewed = issues.every(({ turn }) => turn !== "user");
  const at = (stage: Stage, n: number) => ({ live, stage, n, comes, reviewed });
  if (unsent) return at("unsent", unsent);
  if (coming && listening) return at("sent", coming);
  if (coming) return at(working ? "busy" : "away", coming);
  if (working) return at(listening ? "left" : "working", working);
  return at(listening ? "listening" : "none", 0);
}

export const stamp = (state: { built_at: string | null; events: number }) => `${state.built_at}|${state.events}`;

/** The new view, with every part that stayed the same taken from the old one, so only the rest is drawn anew. */
export const merge = (old: View | null, next: View): View => (old ? merged(old, next, { issues: ({ n }) => n }) : next);
