// What the review page knows, in one immutable object, and how a change of it reaches the screen.
import { flushSync } from "react-dom";
import { recall } from "../../shared/prefs";
import type { Handover, Verdict, View } from "../../shared/types";
import { FILTERS, type Filter, type Notice, type Read } from "./model";
import type { Change, Screens } from "./screen";

/** Each group belongs to the module it is named after, which is the only one to change it. */
interface State {
  // document
  view: View | null;
  /** why the document cannot be read now; it is asked for again until it can */
  trouble: string | null;
  /** the source is newer than the pages */
  stale: boolean;
  building: boolean;
  /** how replies reach the assistant; null until it is known */
  handover: Handover | null;

  // drafts
  /** the issue whose draft was stored last, or could not be, until the author types on */
  saved: { n: number; ok: boolean } | null;

  // replies
  /** the reply that is on its way, or, without a verdict, the one being taken back */
  sending: { n: number; verdict: Verdict | null } | null;
  /** the author has drawn a box once, on any visit, or says they know how to */
  drawn: boolean;

  // browsing
  focus: number | null;
  /** the issue opened last: where a step goes on from when none is open */
  last: number | null;
  /** the replies the author has had before them */
  read: Read;
  /** the issue whose reply box was opened although nothing waits for the author there */
  writing: number | null;
  /** why the reply to the open issue was not taken, until the author types on or leaves it */
  refused: { n: number; why: string } | null;
  /** the issue under the pointer, which shows itself on both sides */
  hot: number | null;
  filter: Filter;
  /** what the author searches for; null while the search is closed */
  query: string | null;
  /** the loose mark that was picked on a page */
  mark: string | null;
  unfiledOpen: boolean;

  // notices
  toast: Notice;
  problem: { text: string; detail?: string } | null;
}

export class Store {
  state: State = {
    view: null,
    trouble: null,
    stale: false,
    building: false,
    handover: null,
    saved: null,
    sending: null,
    drawn: Boolean(recall("drawn")),
    focus: null,
    last: null,
    read: { all: Number.POSITIVE_INFINITY },
    writing: null,
    refused: null,
    hot: null,
    filter: FILTERS.find((key) => key === recall("filter")) ?? "user",
    query: null,
    mark: null,
    unfiledOpen: false,
    toast: { n: 0, what: "toast.deleted", undoable: false, shown: false },
    problem: null,
  };
  readonly screens: Screens = { list: { current: null }, viewer: { current: null }, search: { current: null } };
  private listeners = new Set<() => void>();

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };
  snapshot = () => this.state;

  set(patch: Partial<State>): void {
    this.state = { ...this.state, ...patch };
    for (const listener of this.listeners) listener();
  }

  /** Change what the list shows; it is drawn when this returns. */
  show(patch: Partial<State>, how: Change = "slide"): void {
    const settle = this.screens.list.current?.hold(how);
    flushSync(() => this.set(patch));
    settle?.();
  }
}
