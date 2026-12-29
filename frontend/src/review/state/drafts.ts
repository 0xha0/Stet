import type { ProjectApi } from "../../shared/api";
import type { Issue } from "../../shared/types";
import type { Store } from "./store";

const SAVE_AFTER = 500;

/** Keeps what the author types until the service has it. */
export class Drafts {
  private typed = new Map<number, string>(); // texts that the issues loaded last may not have
  private unsaved = new Set<number>(); // issues whose text in `typed` the service has not confirmed
  private waiting: { n: number; timer: ReturnType<typeof setTimeout> } | null = null;
  private saving: Promise<unknown> | null = null; // the last of the saves that run one after the other
  constructor(
    private store: Store,
    private api: ProjectApi,
  ) {}

  type(n: number, text: string): void {
    if (this.waiting?.n !== n) this.stored();
    this.cancel();
    this.typed.set(n, text);
    this.unsaved.add(n);
    this.store.set({ saved: null });
    this.waiting = { n, timer: setTimeout(this.stored, SAVE_AFTER) };
  }

  /** Store the draft being typed, if any; settles once no save is on its way. */
  stored = async (): Promise<void> => {
    const n = this.waiting?.n;
    this.cancel();
    if (n !== undefined) this.save(n);
    await this.saving;
  };

  /** The draft being typed goes out with a reply: do not store it now, and wait for a save that is on its way. */
  async hold(): Promise<void> {
    this.cancel();
    await this.saving;
  }

  /** Make sure that the service has the text of an issue; rejects with the reason if it does not take it. */
  async confirm(n: number): Promise<void> {
    const failure = await this.save(n);
    if (failure) throw failure;
  }

  /** The service has done something else with the draft of an issue. */
  drop(n: number): void {
    if (this.waiting?.n === n) this.cancel();
    this.typed.delete(n);
    this.unsaved.delete(n);
    if (this.store.state.saved?.n === n) this.store.set({ saved: null });
  }

  /** Try again what the service has not confirmed, except what is being typed or goes out with a reply. */
  retry(): void {
    if (this.saving) return;
    for (const n of this.unsaved) if (n !== this.waiting?.n && n !== this.store.state.sending?.n) this.save(n);
  }

  /** Call before the service is asked for the issues. What it returns puts into the answer what the author is writing,
   * and what the service had not confirmed when it was asked. */
  ask(): (issues: Issue[]) => Issue[] {
    const confirmed = new Map([...this.typed].filter(([n]) => !this.unsaved.has(n)));
    return (issues) => {
      for (const [n, text] of confirmed)
        if (this.typed.get(n) === text && !this.unsaved.has(n) && !this.store.screens.list.current?.writes(n))
          this.typed.delete(n);
      return issues.map((issue) => {
        const draft = this.typed.get(issue.n);
        return draft === undefined ? issue : { ...issue, draft };
      });
    };
  }

  /** The page closes: hand over what the service has not confirmed, without waiting for an answer. */
  handOver(): void {
    this.cancel();
    for (const n of this.unsaved) this.api.draft(n, this.typed.get(n)!, true).catch(() => {});
  }

  private cancel(): void {
    if (this.waiting) clearTimeout(this.waiting.timer);
    this.waiting = null;
  }

  /** Save the text of an issue, after the saves before it, so that the latest text arrives last. Settles with the
   * reason if the service did not take it. */
  private save(n: number): Promise<unknown> {
    const saving = this.saving ? this.saving.then(() => this.give(n)) : this.give(n);
    this.saving = saving;
    saving.then(() => {
      if (this.saving === saving) this.saving = null;
    });
    return saving;
  }

  private async give(n: number): Promise<unknown> {
    if (!this.unsaved.has(n)) return null;
    const text = this.typed.get(n)!;
    const failure = await this.api.draft(n, text).then(
      () => null,
      (error: unknown) => error,
    );
    if (this.typed.get(n) !== text) return failure; // the author typed on
    if (!failure) this.unsaved.delete(n);
    this.store.set({ saved: text || failure ? { n, ok: !failure } : null });
    return failure;
  }
}
