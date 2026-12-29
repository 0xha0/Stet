import { type Message, t } from "../../shared/i18n";
import type { Store } from "./store";

const SHOWN = 3000;
const SHOWN_UNDOABLE = 10000;

/** Says what was done and what went wrong. */
export class Notices {
  private timer?: ReturnType<typeof setTimeout>;
  constructor(private store: Store) {}

  /** Something was done to an issue. */
  done(n: number, what: Message, undoable = false): void {
    clearTimeout(this.timer);
    this.store.set({ toast: { n, what, undoable, shown: true } });
    this.timer = setTimeout(
      () => this.store.set({ toast: { ...this.store.state.toast, shown: false } }),
      undoable ? SHOWN_UNDOABLE : SHOWN,
    );
  }

  failed(what: Message, error: unknown): void {
    this.store.set({ problem: { text: t(what), detail: (error as Error).message } });
  }

  /** The service refused, and its own words say all there is to say. */
  refused(reason: string): void {
    this.store.set({ problem: { text: reason } });
  }

  dismiss = () => this.store.set({ problem: null });
}
