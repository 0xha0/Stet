import { type DiffQuery, type ProjectApi, Refused, type Seen, Unreachable } from "../../shared/api";
import { t } from "../../shared/i18n";
import { kept } from "../../shared/same";
import type { Handover, Issue } from "../../shared/types";
import type { Drafts } from "./drafts";
import { merge, stamp } from "./model";
import type { Notices } from "./notices";
import type { Store } from "./store";

const POLL = 3000;

/** The document as the service has it: loads it and keeps it up to date. */
export class DocumentData {
  private loads = { begun: 0, shown: 0 };
  private diffs = new Map<string, Promise<string>>();
  constructor(
    private store: Store,
    private api: ProjectApi,
    private drafts: Drafts,
    private notices: Notices,
  ) {}

  issue = (n: number | null): Issue | undefined => this.store.state.view?.issues.find((issue) => issue.n === n);

  /** What the author sees of an issue; nothing before the document was built. */
  seen(n: number): Seen | undefined {
    const { view } = this.store.state;
    return view?.built ? { version: view.version, rev: this.issue(n)!.rev } : undefined;
  }

  /** Load once and then whenever the service has something new. `arrived` is called when a built document is there for
   * the first time. Returns what ends it. */
  watch(arrived: () => void): () => void {
    const { store, api, drafts } = this;
    let timer: ReturnType<typeof setTimeout>;
    let over = false;
    let there = false;
    const load = async () => {
      await this.load();
      if (there || !store.state.view?.built) return;
      there = true;
      arrived();
    };
    const poll = async () => {
      try {
        if (!store.state.view) await load();
        const meta = await api.meta();
        drafts.retry();
        if (stamp(meta) !== stamp(store.state.view!)) await load();
        this.reached(meta.handover);
        const { trouble, stale } = store.state;
        if (trouble !== null || stale !== meta.stale) store.set({ trouble: null, stale: meta.stale });
      } catch (error) {
        this.failed(error);
      }
      if (!over) timer = setTimeout(poll, POLL);
    };
    poll();
    return () => {
      over = true;
      clearTimeout(timer);
    };
  }

  async load(): Promise<void> {
    await this.drafts.stored();
    const at = ++this.loads.begun;
    const withDrafts = this.drafts.ask();
    const next = await this.api.view();
    if (at < this.loads.shown) return; // a later answer is on the screen
    this.loads.shown = at;
    this.store.show({ view: merge(this.store.state.view, { ...next, issues: withDrafts(next.issues) }) }, "keep");
  }

  /** Say why the service cannot be asked now, until the document has been read again. */
  failed(error: unknown): void {
    if (error instanceof Unreachable) this.store.set({ trouble: t("review.offline") });
    else if (error instanceof Refused)
      this.store.set({ trouble: error.status === 404 ? t("review.missing") : error.message });
    else console.error(error);
  }

  /** Load after a change that the service took. If that fails the change still counts, and a later load shows it.
   * Returns whether the issues are up to date. */
  async refresh(): Promise<boolean> {
    try {
      await this.load();
      this.reached((await this.api.meta()).handover);
      return true;
    } catch (error) {
      this.failed(error);
      return false;
    }
  }

  /** Show a draft in its issue. */
  write(n: number, draft: string): void {
    const view = this.store.state.view!;
    this.store.set({
      view: { ...view, issues: view.issues.map((issue) => (issue.n === n ? { ...issue, draft } : issue)) },
    });
  }

  private reached(now: Handover): void {
    const { handover } = this.store.state;
    const next = kept<Handover | null>(handover, now);
    if (next !== handover) this.store.set({ handover: next });
  }

  /** From now on every reply goes to the assistant at once, or waits until the author hands it over. */
  goLive = (live: boolean) => this.pass(() => this.api.live(live));

  /** Hand every reply that waits over to the assistant. */
  handOver = () => this.pass(this.api.handOver);

  private async pass(change: () => Promise<Handover>): Promise<void> {
    try {
      this.reached(await change());
    } catch (error) {
      this.notices.failed("handover.failed", error);
    }
  }

  build = async () => {
    this.store.set({ building: true });
    try {
      await this.api.build();
      this.notices.dismiss();
      this.store.set({ stale: false });
      await this.refresh();
    } catch (error) {
      this.notices.failed("review.rebuild.failed", error);
    }
    this.store.set({ building: false });
  };

  /** Built versions do not change, so a diff is asked for once per build. */
  diff = (query: DiffQuery): Promise<string> => {
    const key = JSON.stringify([this.store.state.view?.built_at, query]);
    const known = this.diffs.get(key) ?? this.api.diff(query);
    this.diffs.set(key, known);
    known.catch(() => this.diffs.delete(key));
    return known;
  };
}
