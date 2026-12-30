import { remember } from "../../shared/prefs";
import { same } from "../../shared/same";
import type { Issue, LooseMark } from "../../shared/types";
import type { DocumentData } from "./document";
import { answered, type Browsed, browse, type Choice, type Filter, type Read } from "./model";
import type { Change } from "./screen";
import type { Store } from "./store";

const NONE: Issue[] = [];

/** Where the author is: the open issue, the filter, the search, and what is brought into view. */
export class Browsing {
  private unfolded = new Set<number>(); // earlier replies shown in full
  private known: { issues: Issue[]; choice: Choice; result: Browsed } | null = null;
  constructor(
    private store: Store,
    private document: DocumentData,
    private slug: string,
  ) {}

  /** What the filter and the search leave to see, worked out once for every state. */
  get browsed(): Browsed {
    const { view, filter, query, focus, last, read } = this.store.state;
    const issues = view?.issues ?? NONE;
    const choice = { filter, query, focus, last, read };
    if (this.known?.issues !== issues || !same(this.known.choice, choice))
      this.known = { issues, choice, result: browse(issues, choice) };
    return this.known.result;
  }

  // ---- the open issue ----

  /** Open an issue, or none. `movePage`: and show its place on the pages; `instant`: without the cards and the pages
   * sliding, for steps that follow each other quickly. */
  focus = (n: number | null, movePage = false, instant = false) => {
    const {
      state,
      screens: { list, viewer },
    } = this.store;
    const issue = this.document.issue(n);
    const was = state.focus;
    const target = issue ? issue.n : null;
    this.store.show(
      {
        focus: target,
        writing: state.writing === target ? target : null,
        refused: null,
        last: target ?? state.last,
        read: this.readUntil(was, target),
      },
      instant ? "jump" : "slide",
    );
    list.current?.reveal(target ?? was, instant);
    if (!issue) return;
    list.current?.select(issue.n);
    const far = movePage && issue.page ? (viewer.current?.reveal(issue, instant) ?? 0) : 0;
    if (was !== n && !instant) viewer.current?.stroke(issue.n, far);
  };

  /** Close the open issue and leave everything else where it is. */
  close(how?: Change): void {
    this.store.show({ focus: null, read: this.readUntil(this.store.state.focus) }, how);
  }

  /** What the author has read once these issues were open. */
  private readUntil(...open: (number | null)[]): Read {
    const issues = open.flatMap((n) => this.document.issue(n) ?? []);
    return { ...this.store.state.read, ...Object.fromEntries(issues.map((issue) => [issue.n, answered(issue)])) };
  }

  /** Go to the next issue, or the one before. */
  step = (by: 1 | -1) => {
    const next = by > 0 ? this.browsed.after : this.browsed.before;
    if (next) this.focus(next.n, true, true);
  };

  /** Open the first issue found by the search. */
  first = () => {
    const [first] = this.browsed.found;
    if (first) this.focus(first.n, true, true);
  };

  /** Close the open issue, or the search if none is open. */
  leave = () => {
    if (this.store.state.focus === null && this.store.state.query !== null) this.search(null);
    else this.focus(null);
  };

  hover = (n: number | null) => {
    if (this.store.state.hot !== n) this.store.set({ hot: n });
  };
  unfold = (seq: number) => {
    this.unfolded.add(seq);
  };
  isUnfolded = (seq: number) => this.unfolded.has(seq);

  // ---- its reply box ----

  /** Open the reply box of an issue that does not wait for the author, and put the cursor there. */
  write = (n: number) => {
    this.store.show({ writing: n });
    this.store.screens.list.current?.write(n);
  };

  /** The cursor is in the reply box of an issue: it stays open whatever becomes of the issue. */
  enter = (n: number) => {
    if (this.store.state.writing !== n) this.store.set({ writing: n });
  };

  /** The author types on: why the last reply was not taken no longer matters. */
  type(n: number): void {
    this.store.set({ writing: n, refused: null });
  }

  /** The service has the reply to an issue: its reply box need not stay open. */
  sent(n: number): void {
    if (this.store.state.writing === n) this.store.set({ writing: null });
  }

  /** Keep why a reply was not taken; null forgets it. */
  refuse(refused: { n: number; why: string } | null): void {
    this.store.set({ refused });
  }

  // ---- what is listed ----

  pickFilter = (filter: Filter) => {
    remember("filter", filter);
    this.store.show({ filter }, filter === this.store.state.filter ? "slide" : "fade");
  };

  /** Search the issues for a text; null closes the search. */
  search = (query: string | null) => this.store.show({ query }, "jump");

  /** Open the search and select what it looks for. */
  find = () => {
    if (this.store.state.query === null) this.search("");
    this.store.screens.search.current?.focus();
    this.store.screens.search.current?.select();
  };

  // ---- the pages ----

  zoom = (step: 1 | -1 | 0) => this.store.screens.viewer.current?.zoom(step);
  showMark = (mark: LooseMark) => {
    this.store.screens.viewer.current?.reveal(mark);
  };

  /** Show in the list a loose mark that was picked on a page. */
  pickMark = (key: string) => {
    this.store.show({ mark: key, unfiledOpen: true });
    this.store.screens.list.current?.revealMark();
  };
  openUnfiled = (open: boolean) => this.store.set({ unfiledOpen: open });

  // ---- coming back ----

  /** Remember the place for the next visit in this tab. */
  keepPlace(): void {
    const {
      state,
      screens: { list, viewer },
    } = this.store;
    const place = { focus: state.focus, list: list.current?.place(), pages: viewer.current?.place() };
    try {
      sessionStorage.setItem(`stet-place:${this.slug}`, JSON.stringify(place));
    } catch {
      /* the next visit starts at the top */
    }
  }

  resume(): void {
    const { store } = this;
    store.set({ read: { all: Math.max(0, ...(store.state.view?.issues ?? NONE).map(answered)) } });
    try {
      const place = JSON.parse(sessionStorage.getItem(`stet-place:${this.slug}`) ?? "null");
      if (!place) return;
      if (this.document.issue(place.focus)) store.show({ focus: place.focus }, "jump");
      store.set({ last: place.focus });
      store.screens.list.current?.restore(place.list);
      store.screens.viewer.current?.restore(place.pages);
    } catch {
      /* nothing usable was stored */
    }
  }
}
